from datetime import datetime, timezone
from typing import Literal

from pydantic import BaseModel, Field


class AgentError(BaseModel):
    event: Literal["agent_call_failed", "critic_rejected", "validation_rejected", "workflow_failed"]
    stage: str
    agent: str | None = None
    call_kind: str | None = None
    attempt: int | None = None
    error_type: str | None = None
    message: str
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
