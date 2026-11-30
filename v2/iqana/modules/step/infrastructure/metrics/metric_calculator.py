"""CSV-backed calculator that delegates each operation to a strategy."""
import asyncio
import math
from datetime import date
from pathlib import Path

import pandas as pd

from iqana.shared.ports.sources import Source
from iqana.modules.step.domain.evidence import Measurement
from .metric_strategies import MetricStrategyFactory


def timestamps(values, kind):
    fmt = "%m/%d/%y %H:%M" if kind == "daily" else "%Y-%m-%d %H:%M:%S"
    return pd.to_datetime(values, format=fmt, utc=True)


def daily_series(path, source, columns, start, end, duplicate_keep="last"):
    stamp = "timestamp" if source.kind == "daily" else "Timestamp"
    frame = pd.read_csv(path, usecols=[stamp, *columns])
    frame.index = timestamps(frame.pop(stamp), source.kind)
    frame = frame.sort_index(kind="stable").loc[start.isoformat():end.isoformat()]
    frame = frame[~frame.index.duplicated(keep=duplicate_keep)]
    frame = frame.apply(pd.to_numeric, errors="coerce").replace([math.inf, -math.inf], float("nan"))
    if source.kind == "volume":
        frame = frame.where(frame >= 0)
        return frame.resample("1D").sum(min_count=24)
    if source.kind == "close":
        frame = frame.where(frame > 0)
        return frame[frame.index.hour == 23]
    return frame


def conflicting_duplicate_timestamps(path, source, columns, start, end):
    stamp = "timestamp" if source.kind == "daily" else "Timestamp"
    raw = pd.read_csv(path, usecols=[stamp, *columns])
    raw.index = timestamps(raw.pop(stamp), source.kind)
    raw = raw.sort_index(kind="stable").loc[start.isoformat():end.isoformat()]
    if source.kind == "close":
        raw = raw[raw.index.hour == 23]
    duplicates = raw[raw.index.duplicated(keep=False)]
    conflicts = {}
    for column in columns:
        if duplicates.empty:
            conflicts[column] = []
            continue
        values = pd.to_numeric(duplicates[column], errors="coerce")
        conflicts[column] = [stamp for stamp, group in values.groupby(level=0)
                             if group.nunique(dropna=False) > 1]
    return conflicts


def _absolute_difference(current, alternate):
    if current is None or alternate is None:
        return None
    if isinstance(current, list) and isinstance(alternate, list) and len(current) == len(alternate):
        return [abs(float(left) - float(right)) for left, right in zip(current, alternate)]
    if isinstance(current, (int, float)) and isinstance(alternate, (int, float)):
        return abs(float(current) - float(alternate))
    return None


def temporal_basis(kind):
    if kind == "volume":
        return dict(source_resolution="1h", reported_resolution="1d",
                    aggregation="sum of 24 hourly candles within each UTC day")
    if kind == "close":
        return dict(source_resolution="1h", reported_resolution="1d",
                    aggregation="close of the hourly candle with UTC open time 23:00")
    return dict(source_resolution="1d", reported_resolution="1d",
                aggregation="native daily observation at 00:00 UTC")


def calculate(path, source, requests, start, end, factory):
    columns = list(dict.fromkeys(request.column for request in requests))
    frame = daily_series(path, source, columns, start, end)
    conflicts_by_column = conflicting_duplicate_timestamps(path, source, columns, start, end)
    first_frames = {}
    basis = temporal_basis(source.kind)
    evidence = []
    for request in requests:
        series = frame[request.column].dropna()
        if request.start is not None and request.end is not None:
            values = series.loc[request.start.isoformat():request.end.isoformat()]
            windows = [(f"{request.start}/{request.end}", values, request.start, request.end)]
        else:
            windows = [("period", series, start, end)]
            for year, part in series.groupby(series.index.year):
                window_start = max(start, date(int(year), 1, 1))
                window_end = min(end, date(int(year), 12, 31))
                windows.append((str(year), part, window_start, window_end))
        strategy = factory.for_operation(request.operation)
        for label, values, window_start, window_end in windows:
            result = strategy.calculate(values)
            conflict_dates = conflicts_by_column.get(request.column, [])
            conflicting_count = sum(window_start <= timestamp.date() <= window_end
                                    for timestamp in conflict_dates)
            row = dict(column=request.column, operation=request.operation,
                       window=label, valid_days=len(values),
                       requested_start=window_start.isoformat(),
                       requested_end=window_end.isoformat(),
                       first_day=str(values.index[0].date()) if len(values) else None,
                       last_day=str(values.index[-1].date()) if len(values) else None,
                       temporal_basis=basis,
                       value=result.value)
            row.update(result.details)
            if conflicting_count:
                if request.column not in first_frames:
                    first_frames[request.column] = daily_series(
                        path, source, [request.column], start, end, duplicate_keep="first")
                first_values = first_frames[request.column][request.column].dropna()
                first_values = first_values.loc[window_start.isoformat():window_end.isoformat()]
                first_result = strategy.calculate(first_values)
                sensitivity = {
                    "conflicting_duplicate_timestamps": conflicting_count,
                    "comparison": "current last-row policy versus alternate first-row policy",
                    "first_row_result": first_result.value,
                    "absolute_difference": _absolute_difference(result.value, first_result.value),
                }
                if (isinstance(result.value, (int, float))
                        and isinstance(first_result.value, (int, float))):
                    sensitivity["difference_pct_of_current"] = (
                        abs(float(result.value) - float(first_result.value))
                        / abs(float(result.value)) * 100 if result.value else None)
                row["duplicate_sensitivity"] = sensitivity
            evidence.append(row)
    return evidence


class MetricCalculatorAdapter:
    def __init__(self, folder: Path, factory: MetricStrategyFactory | None = None):
        self.folder = folder
        self.factory = factory or MetricStrategyFactory()

    async def measure(self, source: Source, requests: list[Measurement],
                      start: date, end: date) -> list[dict]:
        path = self.folder / "data" / source.name
        return await asyncio.to_thread(calculate, path, source, requests, start, end, self.factory)
