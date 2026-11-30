from dataclasses import dataclass, field
from datetime import date
from typing import Literal

from pydantic import BaseModel, Field


@dataclass(frozen=True)
class Source:
    name: str
    kind: str
    description: str
    columns: tuple[str, ...]
    first: date
    last: date
    column_coverage: dict[str, tuple[date | None, date | None]] = field(default_factory=dict)


class DataQualityIssue(BaseModel):
    """Severity describes impact on affected data; issues do not stop the whole report."""

    file: str
    code: str
    severity: Literal["info", "warning", "error"] = Field(
        description=("Data impact: info has no material effect; warning is usable but incomplete; "
                     "error means affected values or measurements are unreliable or excluded. "
                     "This severity does not by itself stop report execution."))
    message: str
    count: int = 0
    columns: list[str] = Field(default_factory=list)
    samples: list[str] = Field(default_factory=list)


@dataclass(frozen=True)
class Catalog:
    dictionary: str
    sources: dict[str, Source]
    unavailable: list[str]
    data_quality: list[DataQualityIssue] = field(default_factory=list)


class Selection(BaseModel):
    file: str
    columns: list[str]
    reason: str


class Context(BaseModel):
    market_or_asset: str
    interests: list[str]
    objective: str
    start: date
    end: date
    files: list[Selection]
    missing_information: list[str]
