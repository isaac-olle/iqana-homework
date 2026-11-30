from datetime import datetime, timezone
from typing import Literal
from pydantic import Field

from iqana.shared.ports.agent_results import Findings, ReviewedAgentResult
from ..step_result import StepResult


class MixerStepResult(StepResult):
    kind: Literal["mixer"] = "mixer"
    result: Findings | None = None
    missing_information: list[str] = Field(default_factory=list)

    @classmethod
    def new_succeeded(cls, *, synthesis: Findings, input: dict,
                      execution: ReviewedAgentResult) -> "MixerStepResult":
        return cls(status="completed", result=synthesis, input=input,
                   started_at=execution.started_at or datetime.now(timezone.utc),
                   finished_at=datetime.now(timezone.utc), duration_ms=execution.duration_ms,
                   cost_usd=None, missing_information=synthesis.missing_information,
                   critic_steps=list(execution.critic_steps))

    @classmethod
    def new_failed(cls, *, error: str, input: dict,
                   execution: ReviewedAgentResult | None = None) -> "MixerStepResult":
        now = datetime.now(timezone.utc)
        return cls(status="failed", error=error, input=input,
                   started_at=(execution.started_at if execution else None) or now,
                   finished_at=now, duration_ms=execution.duration_ms if execution else 0,
                   cost_usd=None,
                   critic_steps=list(execution.critic_steps) if execution else [])
