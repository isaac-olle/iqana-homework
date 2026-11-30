from typing import Literal
from dataclasses import dataclass
from datetime import datetime

from pydantic import BaseModel, Field
from iqana.modules.step.domain.step_result import StepResult

QualityRating = Literal["good", "acceptable", "poor"]
AcceptanceThreshold = Literal["good", "acceptable"]


class EvidenceReference(BaseModel):
    file: str = Field(min_length=1)
    column: str = Field(min_length=1)
    operation: str = Field(min_length=1)
    window: str = Field(min_length=1)


class AnalyticalFinding(BaseModel):
    observation: str = Field(min_length=1)
    observed_relationship: str = Field(min_length=1)
    interpretation: str = Field(min_length=1)
    hypothesis_and_limits: str = Field(min_length=1)
    evidence: list[EvidenceReference] = Field(min_length=1)


class Findings(BaseModel):
    findings: list[AnalyticalFinding]
    missing_information: list[str]


class Review(BaseModel):
    rating: QualityRating
    feedback: str


class CriticStepResult(StepResult):
    """One generic Critic decision made during a reviewed agent step."""

    kind: Literal["critic"] = "critic"

    attempt: int
    rating: QualityRating | None
    acceptance_threshold: AcceptanceThreshold | None
    approved: bool
    feedback: str | None = None


@dataclass(frozen=True)
class ReviewedAgentResult:
    output: BaseModel
    critic_steps: tuple[CriticStepResult, ...]
    started_at: datetime | None = None
    duration_ms: float = 0


class ReviewFailed(Exception):
    pass


StepResult.model_rebuild(_types_namespace={"CriticStepResult": CriticStepResult})
CriticStepResult.model_rebuild()
