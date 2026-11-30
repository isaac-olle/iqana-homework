"""Adapter: reads the Binance CSV (1H) and resamples it to daily candles."""

from __future__ import annotations

from pathlib import Path
from datetime import date

import pandas as pd

from iqana.modules.dataset.domain.candle import Candle
from iqana.modules.dataset.domain.errors import DatasetFormatError

TIMESTAMP_COLUMN = "Timestamp"
TIMESTAMP_FORMAT = "%Y-%m-%d %H:%M:%S"


class CsvCandleLoader:
    def __init__(
        self,
        column: str = "BTCUSDT",
        timestamp_column: str = TIMESTAMP_COLUMN,
        timestamp_format: str | None = TIMESTAMP_FORMAT,
        start_date: date | None = None,
        end_date: date | None = None,
    ) -> None:
        self._column = column
        self._timestamp_column = timestamp_column
        self._timestamp_format = timestamp_format
        self._start_date = start_date
        self._end_date = end_date

    def load(self, path: Path) -> list[Candle]:
        # SCALABILITY WARNING: the whole file (only 2 columns) is read into memory.
        # Fine up to a few million rows. For much larger files,
        # read in blocks (`chunksize`) keeping only the last price of each day
        # (memory proportional to the days, not the rows; requires the file
        # sorted by time) or move to Parquet/DuckDB. The rest of the pipeline
        # only sees daily candles, so only this adapter needs to change.
        df = pd.read_csv(path, usecols=lambda c: c in (self._timestamp_column, self._column))
        missing = {self._timestamp_column, self._column} - set(df.columns)
        if missing:
            raise DatasetFormatError(f"{path.name}: missing columns {sorted(missing)}")
        try:
            index = pd.to_datetime(df[self._timestamp_column], format=self._timestamp_format)
        except ValueError as exc:
            raise DatasetFormatError(f"{path.name}: invalid date format: {exc}") from exc

        prices = pd.Series(df[self._column].to_numpy(), index=index).dropna()
        daily = prices.resample("D").last().dropna()
        if self._start_date is not None:
            daily = daily[daily.index.date >= self._start_date]
        if self._end_date is not None:
            daily = daily[daily.index.date <= self._end_date]
        return [Candle(day=ts.date(), close=float(v)) for ts, v in daily.items()]
