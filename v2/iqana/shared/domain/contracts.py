"""Contracts that shared infrastructure implements and that modules depend on."""
from __future__ import annotations

from collections.abc import Awaitable, Callable
from typing import Protocol, TypeVar

from pydantic import BaseModel

from iqana.shared.events import Event
from iqana.shared.ports.agent_gateway import AgentExecution, AgentRequest
from iqana.shared.ports.agent_results import (
    AcceptanceThreshold, CriticStepResult, ReviewedAgentResult,
)

T = TypeVar("T", bound=BaseModel)
Result = TypeVar("Result", bound=BaseModel)
ReviewRequest = TypeVar("ReviewRequest", contravariant=True)
Candidate = TypeVar("Candidate", bound=BaseModel, contravariant=True)
E = TypeVar("E", bound=Event)
EventHandler = Callable[[E], Awaitable[None]]


class AgentGateway(Protocol):
    """Runs one model request and returns its output with the usage and cost."""

    async def run(self, request: AgentRequest[T]) -> AgentExecution[T]: ...


class EventBus(Protocol):
    def subscribe(self, event_class: type[E], handler: EventHandler[E]) -> None:
        """Run `handler` for every published event of `event_class`."""
        ...

    async def publish(self, event: Event) -> None:
        """Hand `event` to its subscribers without waiting for them to finish."""
        ...


class Reviewer(Protocol[ReviewRequest, Candidate]):
    name: str

    async def review(self, request: ReviewRequest,
                     candidate: Candidate, agent_name: str, flavour: str,
                     acceptance_threshold: AcceptanceThreshold, attempt: int,
                     run_id: str) -> AgentExecution[CriticStepResult]: ...


class Critic(Protocol):
    name: str

    async def review(self, stage: str, flavor: str, inputs: dict,
                     candidate: BaseModel, acceptance_threshold: AcceptanceThreshold,
                     attempt: int) -> AgentExecution[CriticStepResult]: ...


class CriticManagerPort(Protocol):
    async def review(self, request, candidate: BaseModel, *, auxiliar_step_id: str,
                     run_id: str, agent_name: str, flavour: str,
                     acceptance_threshold: AcceptanceThreshold,
                     rebuild: Callable[[object, BaseModel, CriticStepResult], Awaitable[BaseModel]]
                     ) -> ReviewedAgentResult: ...


class ModelCallRunner(Protocol):
    async def execute(self, *, run_id: str, stage: str, attempt: int,
                      call_kind: str, agent: str, reviewed_step: bool,
                      operation: Callable[[], Awaitable[AgentExecution[Result]]]
                      ) -> Result: ...
