"""Primary ports shared by all agents and use cases."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True)
class AgentRequest:
    """Provider-neutral description of one agent invocation."""

    name: str
    role: str
    instructions: str
    prompt: str
    model: str | None = None


class AgentGateway(Protocol):
    """The only primary application port for invoking an LLM agent."""

    def run(self, request: AgentRequest) -> str:
        ...


class EventBus(Protocol):
    """Publish workflow events to decoupled subscribers."""

    def publish(self, event: "WorkflowEvent") -> None:
        ...

    def subscribe(self, handler: "EventHandler") -> None:
        ...


class EventHandler(Protocol):
    def __call__(self, event: "WorkflowEvent") -> None:
        ...


class WorkflowEvent:
    """Immutable-enough event envelope shared by workflow observers."""

    def __init__(self, run_id: str, name: str, data: dict[str, object]) -> None:
        self.run_id = run_id
        self.name = name
        self.data = data
