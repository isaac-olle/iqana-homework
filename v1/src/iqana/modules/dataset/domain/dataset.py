"""`Dataset` aggregate: source identity and analysis metadata."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from pathlib import Path


@dataclass(frozen=True)
class Dataset:
    path: Path
    asset: str | None = "BTCUSDT"
    series_type: str = "price"
    description: str | None = None
    timestamp_column: str = "Timestamp"
    timestamp_format: str | None = "%Y-%m-%d %H:%M:%S"
    analysis_columns: tuple[str, ...] = ()
    context_anchor_column: str | None = None
    start_date: date | None = None
    end_date: date | None = None

    @property
    def name(self) -> str:
        return self.path.stem
