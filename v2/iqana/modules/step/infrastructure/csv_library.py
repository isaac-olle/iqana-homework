"""File-backed source catalog."""
import asyncio
from pathlib import Path
import re

import pandas as pd
import numpy as np

from iqana.shared.ports.sources import Catalog, DataQualityIssue, Source


def timestamps(values, kind):
    fmt = "%m/%d/%y %H:%M" if kind == "daily" else "%Y-%m-%d %H:%M:%S"
    return pd.to_datetime(values, format=fmt, utc=True)


def discover(folder: Path):
    dictionary = (folder / "data_dictionary.md").read_text()
    descriptions = dict(re.findall(r"^\| `([^`]+\.csv)` \| ([^|]+) \|", dictionary, re.M))
    sources = {}
    unavailable = []
    data_quality = []
    for path in sorted((folder / "data").glob("*.csv")):
        description = descriptions.get(path.name, "").strip()
        if path.name.startswith("btc_glassnode_"):
            kind = "daily"
        elif path.name.startswith("binance_futures_quote_asset_volume_"):
            kind = "volume"
        elif path.name.startswith("binance_futures_close_price_"):
            kind = "close"
        else:
            unavailable.append(f"{path.name}: format pendent de definir")
            continue
        stamp = "timestamp" if kind == "daily" else "Timestamp"
        if not description:
            unavailable.append(f"{path.name}: dictionary definition is missing")
            continue
        try:
            frame = pd.read_csv(path)
            columns = tuple(c for c in frame.columns if c != stamp)
            dates = timestamps(frame[stamp], kind)
            if dates.empty or dates.isna().any():
                invalid_count = int(dates.isna().sum())
                if dates.dropna().empty:
                    raise ValueError("all timestamps are invalid")
                data_quality.append(DataQualityIssue(
                    file=path.name, code="invalid_timestamps", severity="error",
                    message=f"{invalid_count} rows have invalid timestamps and are excluded from coverage.",
                    count=invalid_count))
            valid = frame.loc[dates.notna()].copy()
            valid_dates = dates[dates.notna()]
            duplicate_mask = valid_dates.duplicated(keep=False)
            duplicate_rows = valid.loc[duplicate_mask.to_numpy()]
            duplicate_dates = valid_dates[duplicate_mask]
            conflict_dates = []
            conflict_columns = set()
            exact_duplicate_groups = 0
            if not duplicate_rows.empty:
                for duplicate_date, group in duplicate_rows.groupby(duplicate_dates.to_numpy()):
                    differing = [column for column in columns
                                 if group[column].nunique(dropna=False) > 1]
                    if differing:
                        conflict_dates.append(duplicate_date)
                        conflict_columns.update(differing)
                    else:
                        exact_duplicate_groups += len(group) - 1
            if exact_duplicate_groups:
                data_quality.append(DataQualityIssue(
                    file=path.name, code="exact_duplicate_timestamps", severity="info",
                    message=(f"{exact_duplicate_groups} duplicate timestamp rows are identical; "
                             "removing the duplicates does not change metric values."),
                    count=exact_duplicate_groups,
                    samples=[str(value) for value in duplicate_dates.unique()[:10]]))
            if conflict_dates:
                data_quality.append(DataQualityIssue(
                    file=path.name, code="conflicting_duplicate_timestamps", severity="error",
                    message=(f"{len(conflict_dates)} timestamps contain conflicting values. "
                             "Calculations currently keep the last row for each duplicate timestamp; "
                             "that choice may change the affected measurements."),
                    count=len(conflict_dates), columns=sorted(conflict_columns),
                    samples=[str(value) for value in conflict_dates[:10]]))

            unique_dates = pd.DatetimeIndex(valid_dates).drop_duplicates().sort_values()
            if len(unique_dates) > 1:
                frequency = "1D" if kind == "daily" else "1h"
                expected_dates = pd.date_range(unique_dates[0], unique_dates[-1], freq=frequency)
                missing_dates = expected_dates.difference(unique_dates)
                if len(missing_dates):
                    data_quality.append(DataQualityIssue(
                        file=path.name, code="missing_timestamps", severity="warning",
                        message=f"{len(missing_dates)} expected {frequency} timestamps are absent.",
                        count=len(missing_dates), samples=[str(value) for value in missing_dates[:10]]))

            valid = valid.assign(_parsed_timestamp=valid_dates.to_numpy())
            numeric = valid[list(columns)].apply(pd.to_numeric, errors="coerce")
            invalid_numeric = {column: int((valid[column].notna() & numeric[column].isna()).sum())
                               for column in columns}
            invalid_numeric = {column: count for column, count in invalid_numeric.items() if count}
            if invalid_numeric:
                data_quality.append(DataQualityIssue(
                    file=path.name, code="non_numeric_values", severity="error",
                    message="Some non-empty metric cells cannot be parsed as numbers.",
                    count=sum(invalid_numeric.values()), columns=sorted(invalid_numeric)))
            numeric.index = pd.DatetimeIndex(valid["_parsed_timestamp"])
            numeric = numeric[~numeric.index.duplicated(keep="last")].sort_index()
            finite = numeric.replace([np.inf, -np.inf], np.nan)
            if kind == "volume":
                finite = finite.where(finite >= 0)
                usable = finite.resample("1D").sum(min_count=24)
            elif kind == "close":
                finite = finite.where(finite > 0)
                usable = finite[finite.index.hour == 23]
            else:
                usable = finite
            column_coverage = {}
            for column in columns:
                values = usable[column].dropna()
                column_coverage[column] = (
                    values.index[0].date() if not values.empty else None,
                    values.index[-1].date() if not values.empty else None)
            source = Source(path.name, kind, description, columns,
                            unique_dates.min().date(), unique_dates.max().date(), column_coverage)
            sources[path.name] = source

            if np.isinf(numeric.to_numpy(dtype=float)).any():
                infinite_columns = [column for column in columns
                                    if np.isinf(numeric[column].to_numpy(dtype=float)).any()]
                data_quality.append(DataQualityIssue(
                    file=path.name, code="infinite_values", severity="error",
                    message="Infinite values occur in metric cells.", columns=infinite_columns))
            if kind == "volume":
                negative = [column for column in columns if (numeric[column].dropna() < 0).any()]
                if negative:
                    data_quality.append(DataQualityIssue(
                        file=path.name, code="negative_volume", severity="error",
                        message="Negative values occur in volume columns.", columns=negative))
            if kind == "close":
                nonpositive = [column for column in columns if (numeric[column].dropna() <= 0).any()]
                if nonpositive:
                    data_quality.append(DataQualityIssue(
                        file=path.name, code="nonpositive_price", severity="error",
                        message="Zero or negative values occur in close-price columns.", columns=nonpositive))
        except (ValueError, OSError) as exc:
            unavailable.append(f"{path.name}: {exc}")
    for name in sorted(descriptions):
        if not (folder / "data" / name).is_file():
            unavailable.append(f"{name}: file is missing")
    return Catalog(dictionary, sources, unavailable, data_quality)


class CsvLibrary:
    def __init__(self, folder: Path):
        self.folder = folder
        self._catalog_cache = None
        self._catalog_lock = asyncio.Lock()

    async def catalog(self) -> Catalog:
        async with self._catalog_lock:
            if self._catalog_cache is None:
                self._catalog_cache = await asyncio.to_thread(discover, self.folder)
            return self._catalog_cache

    async def series(self, file: str, column: str, start=None, end=None) -> dict:
        catalog = await self.catalog()
        source = catalog.sources.get(file)
        if source is None:
            raise KeyError(f"Unknown or unavailable data file: {file}")
        if column not in source.columns:
            raise KeyError(f"Column {column!r} is not available in {file!r}")
        if start is not None and end is not None and start > end:
            raise ValueError("The start date must be on or before the end date.")
        issues = [issue.model_dump(mode="json") for issue in catalog.data_quality
                  if issue.file == source.name and (not issue.columns or column in issue.columns)]
        return await asyncio.to_thread(self._read_series, source, column, start, end, issues)

    def _read_series(self, source: Source, column: str, start, end, data_quality: list[dict]) -> dict:
        from iqana.modules.step.infrastructure.metrics.metric_calculator import daily_series

        path = self.folder / "data" / source.name
        frame = daily_series(path, source, [column], source.first, source.last)
        values = frame[column].dropna()
        available_first = values.index[0].date().isoformat() if not values.empty else None
        available_last = values.index[-1].date().isoformat() if not values.empty else None
        if start is not None:
            values = values.loc[start.isoformat():]
        if end is not None:
            values = values.loc[:end.isoformat()]
        points = [{"date": index.date().isoformat(), "value": float(value)}
                  for index, value in values.items()]
        if source.kind == "volume":
            aggregation = "sum of 24 hourly candles within each UTC day"
            resolution = "1h"
        elif source.kind == "close":
            aggregation = "close of the hourly candle with UTC open time 23:00"
            resolution = "1h"
        else:
            aggregation = "native daily observation at 00:00 UTC"
            resolution = "1d"
        return dict(file=source.name, column=column, kind=source.kind,
                    description=source.description, first=available_first, last=available_last,
                    source_resolution=resolution, displayed_resolution="1d",
                    aggregation=aggregation, data_quality=data_quality, points=points)
