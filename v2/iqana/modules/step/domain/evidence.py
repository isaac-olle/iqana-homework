from datetime import date
from typing import Literal
from pydantic import BaseModel, Field
from iqana.shared.ports.agent_results import AnalyticalFinding


class EvidenceRequest(BaseModel):
    file: str
    column: str
    operation: Literal["first_last", "last", "range", "mean", "sum", "change_pct"]
    start: date | None = None
    end: date | None = None


class AnalysisTurn(BaseModel):
    findings: list[AnalyticalFinding]
    evidence_requests: list[EvidenceRequest] = Field(default_factory=list)
    missing_information: list[str] = Field(default_factory=list)


class Measurement(BaseModel):
    column: str
    operation: Literal["first_last", "last", "range", "mean", "sum", "change_pct"]
    start: date | None = None
    end: date | None = None



