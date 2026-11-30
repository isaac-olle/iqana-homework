from datetime import datetime
from math import isfinite
from typing import TYPE_CHECKING, Literal

from pydantic import BaseModel, ConfigDict, Field
if TYPE_CHECKING:
    from iqana.shared.ports.agent_results import CriticStepResult
from .stepResults.agent_error import AgentError


class StepResult(BaseModel):
    """Common interface for typed report workflow step results."""

    model_config = ConfigDict(validate_assignment=True, frozen=True)

    kind: str
    status: Literal["completed", "failed"]
    started_at: datetime
    finished_at: datetime
    duration_ms: float
    cost_usd: float | None
    input: dict | None = None
    error: str | None = None
    file: str | None = None
    critic_steps: list["CriticStepResult"] = Field(default_factory=list)
    agent_errors: list[AgentError] = Field(default_factory=list)

    def equals_status(self, status: Literal["completed", "failed"]) -> bool:
        return self.status == status

    def to_primitives(self) -> dict:
        """Return this step result using JSON-safe primitive values."""
        return self.model_dump(mode="json")

    def __init__(self, **data):
        super().__init__(**data)
        if not isfinite(self.duration_ms) or self.duration_ms < 0:
            raise ValueError("Step duration must be finite and non-negative.")
        if self.cost_usd is not None and (not isfinite(self.cost_usd) or self.cost_usd < 0):
            raise ValueError("Step cost must be finite and non-negative.")
        if self.status == "failed" and not self.error:
            raise ValueError("A failed step result must include an error.")
