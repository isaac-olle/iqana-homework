"""Build weighted standard and recent-detail summaries from daily source data."""
import asyncio
import math
from datetime import date, datetime, timezone
from time import perf_counter
from pathlib import Path
from typing import Literal

import pandas as pd
from pydantic import BaseModel, Field

from iqana.shared.ports.sources import Selection, Source
from iqana.modules.step.domain.stepResults.swapper_step_result import SwapperStepResult
from .metrics.metric_calculator import daily_series


class ColumnScan(BaseModel):
    valid_days: int
    first: float
    last: float
    minimum: float
    minimum_date: date
    maximum: float
    maximum_date: date
    mean: float
    std_dev: float
    change_pct: float | None


class ScanChunk(BaseModel):
    """One window of the scan, in the format the Insighter and the Data Analyzer read."""

    id: str
    start: date
    end: date
    recency_weight: float = Field(ge=0, le=1)
    granularity: Literal["standard", "recent_detail"]
    columns: dict[str, ColumnScan]


def summarize_chunks(frame: pd.DataFrame, chunk_rows: int, overlap_rows: int,
                     *, prefix: str = "chunk",
                     granularity: Literal["standard", "recent_detail"] = "standard",
                     recency_floor: float = 0.15) -> list[ScanChunk]:
    chunks = []
    frame = frame.dropna(how="all")
    if frame.empty:
        return chunks
    step = chunk_rows - overlap_rows
    offset = 0
    while offset < len(frame):
        part = frame.iloc[offset:offset + chunk_rows]
        columns = {}
        for column in part.columns:
            values = part[column].dropna()
            if values.empty:
                continue
            first = float(values.iloc[0])
            last = float(values.iloc[-1])
            minimum_at = values.idxmin()
            maximum_at = values.idxmax()
            columns[column] = ColumnScan(
                valid_days=len(values), first=first, last=last,
                minimum=float(values.loc[minimum_at]), minimum_date=minimum_at.date(),
                maximum=float(values.loc[maximum_at]), maximum_date=maximum_at.date(),
                mean=float(values.mean()), std_dev=float(values.std(ddof=0)),
                change_pct=float(100 * (last / first - 1)) if first else None,
            )
        if columns:
            chunks.append((part.index[0].date(), part.index[-1].date(), columns))
        if offset + chunk_rows >= len(frame):
            break
        offset += step

    total = len(chunks)
    date_span = (frame.index[-1].date() - frame.index[0].date()).days
    result = []
    for index, (chunk_start, chunk_end, columns) in enumerate(chunks, start=1):
        if granularity == "standard":
            position = index / total
        elif date_span == 0:
            position = 1.0
        else:
            position = (chunk_end - frame.index[0].date()).days / date_span
        position = min(1.0, max(0.0, position))
        weight = recency_floor + (1 - recency_floor) * position**2
        result.append(ScanChunk(
            id=f"{prefix}_{index:04d}", start=chunk_start, end=chunk_end,
            recency_weight=weight, granularity=granularity, columns=columns,
        ))
    return result


def scan(path: Path, source: Source, selection: Selection, start: date, end: date,
         chunk_rows: int, overlap_rows: int, recent_detail_fraction: float,
         detail_chunk_rows: int, detail_overlap_rows: int,
         recency_floor: float) -> list[ScanChunk]:
    frame = daily_series(path, source, selection.columns, start, end).dropna(how="all")
    standard = summarize_chunks(
        frame, chunk_rows, overlap_rows, prefix="chunk", granularity="standard",
        recency_floor=recency_floor)
    if len(frame) <= detail_chunk_rows:
        return standard

    recent_rows = min(len(frame), max(detail_chunk_rows, math.ceil(len(frame) * recent_detail_fraction)))
    recent_frame = frame.iloc[-recent_rows:]
    detailed = summarize_chunks(
        recent_frame, detail_chunk_rows, detail_overlap_rows, prefix="recent",
        granularity="recent_detail", recency_floor=recency_floor)
    full_span = (frame.index[-1].date() - frame.index[0].date()).days
    if full_span:
        detailed = [
            chunk.model_copy(update={
                "recency_weight": recency_floor + (1 - recency_floor) * min(
                    1.0, max(0.0, (chunk.end - frame.index[0].date()).days / full_span)
                ) ** 2
            })
            for chunk in detailed
        ]
    else:
        detailed = [chunk.model_copy(update={"recency_weight": 1.0}) for chunk in detailed]
    return [*standard, *detailed]


class CsvSwapper:
    """Normalize selected data daily and produce standard plus recent-detail chunks."""

    def __init__(self, folder: Path, chunk_rows: int = 90, overlap_rows: int = 10,
                 recent_detail_fraction: float = 0.25, detail_chunk_rows: int = 30,
                 detail_overlap_rows: int = 5, recency_floor: float = 0.15):
        if chunk_rows < 1 or overlap_rows < 0 or overlap_rows >= chunk_rows:
            raise ValueError("chunk_rows must be greater than overlap_rows, and overlap_rows must be non-negative")
        if detail_chunk_rows < 1 or detail_overlap_rows < 0 or detail_overlap_rows >= detail_chunk_rows:
            raise ValueError("detail_chunk_rows must be greater than detail_overlap_rows, and detail_overlap_rows must be non-negative")
        if not 0 < recent_detail_fraction <= 1:
            raise ValueError("recent_detail_fraction must be greater than 0 and at most 1")
        if not 0 <= recency_floor < 1:
            raise ValueError("recency_floor must be at least 0 and less than 1")
        self.folder = folder
        self.chunk_rows = chunk_rows
        self.overlap_rows = overlap_rows
        self.recent_detail_fraction = recent_detail_fraction
        self.detail_chunk_rows = detail_chunk_rows
        self.detail_overlap_rows = detail_overlap_rows
        self.recency_floor = recency_floor

    async def swap(self, source: Source, selection: Selection,
                   start: date, end: date) -> SwapperStepResult:
        started_at = datetime.now(timezone.utc)
        started = perf_counter()
        path = self.folder / "data" / source.name
        chunks = await asyncio.to_thread(
            scan, path, source, selection, start, end, self.chunk_rows, self.overlap_rows,
            self.recent_detail_fraction, self.detail_chunk_rows, self.detail_overlap_rows,
            self.recency_floor)
        return SwapperStepResult(
            file=selection.file, status="completed",
            input={"file": source.name, "columns": list(selection.columns),
                   "start": start.isoformat(), "end": end.isoformat()},
            started_at=started_at, finished_at=datetime.now(timezone.utc),
            duration_ms=round((perf_counter() - started) * 1000, 2), cost_usd=None,
            chunks=[chunk.model_dump(mode="json") for chunk in chunks])
