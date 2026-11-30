from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Generic, TypeVar

from pydantic import BaseModel

T = TypeVar("T", bound=BaseModel)


@dataclass(frozen=True)
class ModelUsage:
    requests: int = 0
    input: int = 0
    cached_input: int = 0
    output: int = 0
    reasoning: int = 0
    total: int = 0


@dataclass(frozen=True)
class AgentRequest(Generic[T]):
    name: str
    instructions: str
    payload: dict
    output_type: type[T]


@dataclass(frozen=True)
class AgentExecution(Generic[T]):
    output: T
    model: str
    duration_ms: float
    money_usd: float | None
    usage: ModelUsage
    started_at: datetime | None = None
    started_counter: float | None = None
