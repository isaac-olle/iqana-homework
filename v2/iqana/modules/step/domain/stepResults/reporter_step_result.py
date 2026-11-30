from datetime import datetime, timezone
from typing import Literal

from pydantic import BaseModel, model_validator

from iqana.shared.ports.agent_results import ReviewedAgentResult
from ..step_result import StepResult


class ReportDraft(BaseModel):
    text: str


class ReporterStepResult(StepResult):
    kind: Literal["reporter"] = "reporter"
    result: ReportDraft | None = None

    @classmethod
    def new_succeeded(cls, *, draft: ReportDraft, input: dict,
                      execution: ReviewedAgentResult) -> "ReporterStepResult":
        return cls(status="completed", result=draft, input=input,
                   started_at=execution.started_at or datetime.now(timezone.utc),
                   finished_at=datetime.now(timezone.utc), duration_ms=execution.duration_ms,
                   cost_usd=None, critic_steps=list(execution.critic_steps))

    @classmethod
    def new_failed(cls, *, error: str, input: dict,
                   execution: ReviewedAgentResult | None = None) -> "ReporterStepResult":
        now = datetime.now(timezone.utc)
        return cls(status="failed", error=error, input=input,
                   started_at=(execution.started_at if execution else None) or now,
                   finished_at=now, duration_ms=execution.duration_ms if execution else 0,
                   cost_usd=None,
                   critic_steps=list(execution.critic_steps) if execution else [])

    @model_validator(mode="after")
    def enforce_non_empty_report(self):
        if self.status == "completed" and (self.result is None or not self.result.text.strip()):
            raise ValueError("The final report is empty.")
        return self
