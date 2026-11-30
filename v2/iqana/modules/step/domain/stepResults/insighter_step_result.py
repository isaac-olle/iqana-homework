from datetime import datetime, timezone
from typing import Literal

from pydantic import Field

from iqana.shared.ports.agent_results import ReviewedAgentResult
from ..step_result import StepResult

NO_INSIGHTS = {"insights": []}


class InsighterStepResult(StepResult):
    """Leads the Insighter suggests following. They are kept as the agent returned them;
    the domain passes them to the Data Analyzer without interpreting them."""

    kind: Literal["insighter"] = "insighter"
    result: dict | None = None
    missing_information: list[str] = Field(default_factory=list)

    @classmethod
    def new_succeeded(cls, *, file: str, input: dict, insights: dict,
                      execution: ReviewedAgentResult) -> "InsighterStepResult":
        return cls(file=file, status="completed", input=input, result=insights,
                   started_at=execution.started_at or datetime.now(timezone.utc),
                   finished_at=datetime.now(timezone.utc), duration_ms=execution.duration_ms,
                   cost_usd=None, critic_steps=list(execution.critic_steps))

    @classmethod
    def new_failed(cls, *, file: str, error: str, input: dict,
                   missing_information: list[str]) -> "InsighterStepResult":
        now = datetime.now(timezone.utc)
        return cls(file=file, status="failed", error=error, input=input, result=dict(NO_INSIGHTS),
                   started_at=now, finished_at=now, duration_ms=0, cost_usd=None,
                   missing_information=missing_information)
