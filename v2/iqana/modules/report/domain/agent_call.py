"""Lifecycle events for one reviewed model invocation."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from math import isfinite
from typing import ClassVar, TypeAlias
from uuid import uuid4


@dataclass(frozen=True)
class TokenUsage:
    requests: int = 0
    input: int = 0
    cached_input: int = 0
    output: int = 0
    reasoning: int = 0
    total: int = 0

    def __post_init__(self) -> None:
        if any(value < 0 for value in (self.requests, self.input, self.cached_input,
                                       self.output, self.reasoning, self.total)):
            raise ValueError("Token usage values cannot be negative.")


@dataclass(frozen=True)
class AgentCallStarted:
    event_type: ClassVar[str] = "agent_call_started"
    call_id: str
    run_id: str
    stage: str
    attempt: int
    call_kind: str
    agent: str
    reviewed_step: bool
    occurred_at: datetime


@dataclass(frozen=True)
class AgentCallCompleted:
    event_type: ClassVar[str] = "agent_call_completed"
    call_id: str
    run_id: str
    stage: str
    attempt: int
    call_kind: str
    agent: str
    reviewed_step: bool
    model: str
    occurred_at: datetime
    duration_ms: float
    money_usd: float | None
    usage: TokenUsage


@dataclass(frozen=True)
class AgentCallFailed:
    event_type: ClassVar[str] = "agent_call_failed"
    call_id: str
    run_id: str
    stage: str
    attempt: int
    call_kind: str
    agent: str
    reviewed_step: bool
    occurred_at: datetime
    duration_ms: float
    error_type: str
    message: str


AgentCallEvent: TypeAlias = AgentCallStarted | AgentCallCompleted | AgentCallFailed


class AgentCall:
    """One model invocation; owns its lifecycle and pending domain events."""

    def __init__(self, *, call_id: str, run_id: str, stage: str, attempt: int,
                 call_kind: str, agent: str, reviewed_step: bool):
        if not run_id.strip() or not stage.strip() or not agent.strip():
            raise ValueError("An agent call requires a run, stage, and agent name.")
        if attempt < 1:
            raise ValueError("An agent call attempt must be positive.")
        self._call_id = call_id
        self._run_id = run_id
        self._stage = stage
        self._attempt = attempt
        self._call_kind = call_kind
        self._agent = agent
        self._reviewed_step = reviewed_step
        self._status = "running"
        self._pending_events: list[AgentCallEvent] = []

    @property
    def call_id(self) -> str:
        return self._call_id

    @property
    def run_id(self) -> str:
        return self._run_id

    @property
    def stage(self) -> str:
        return self._stage

    @property
    def attempt(self) -> int:
        return self._attempt

    @property
    def call_kind(self) -> str:
        return self._call_kind

    @property
    def agent(self) -> str:
        return self._agent

    @property
    def reviewed_step(self) -> bool:
        return self._reviewed_step

    @property
    def status(self) -> str:
        return self._status

    @classmethod
    def start(cls, *, run_id: str, stage: str, attempt: int,
              call_kind: str, agent: str, reviewed_step: bool) -> AgentCall:
        call = cls(call_id=uuid4().hex, run_id=run_id, stage=stage, attempt=attempt,
                   call_kind=call_kind, agent=agent, reviewed_step=reviewed_step)
        call._pending_events.append(AgentCallStarted(
            call_id=call.call_id, run_id=run_id, stage=stage, attempt=attempt,
            call_kind=call_kind, agent=agent, reviewed_step=reviewed_step,
            occurred_at=datetime.now(timezone.utc)))
        return call

    def complete(self, *, model: str, duration_ms: float, money_usd: float | None,
                 usage: TokenUsage) -> None:
        self._ensure_running()
        if not model.strip():
            raise ValueError("A completed agent call requires a model name.")
        if not isfinite(duration_ms) or duration_ms < 0:
            raise ValueError("Agent call duration must be a finite non-negative number.")
        if money_usd is not None and (not isfinite(money_usd) or money_usd < 0):
            raise ValueError("Agent call cost must be a finite non-negative number.")
        self._status = "completed"
        self._pending_events.append(AgentCallCompleted(
            call_id=self._call_id, run_id=self._run_id, stage=self._stage,
            attempt=self._attempt, call_kind=self._call_kind, agent=self._agent,
            reviewed_step=self._reviewed_step,
            model=model, occurred_at=datetime.now(timezone.utc),
            duration_ms=max(0.0, duration_ms), money_usd=money_usd, usage=usage))

    def fail(self, *, duration_ms: float, error_type: str, message: str) -> None:
        self._ensure_running()
        if not isfinite(duration_ms) or duration_ms < 0:
            raise ValueError("Agent call duration must be a finite non-negative number.")
        self._status = "failed"
        self._pending_events.append(AgentCallFailed(
            call_id=self._call_id, run_id=self._run_id, stage=self._stage,
            attempt=self._attempt, call_kind=self._call_kind, agent=self._agent,
            reviewed_step=self._reviewed_step,
            occurred_at=datetime.now(timezone.utc), duration_ms=max(0.0, duration_ms),
            error_type=error_type, message=message[:2000]))

    def pull_events(self) -> list[AgentCallEvent]:
        events, self._pending_events = self._pending_events, []
        return events

    def _ensure_running(self) -> None:
        if self._status != "running":
            raise ValueError(f"Agent call {self._call_id} is already {self._status}.")
