"""Reusable execution and retry behavior, independent of prompt storage."""
from abc import ABC, abstractmethod
from datetime import datetime, timezone
from time import perf_counter
from typing import TypeVar
from uuid import uuid4

from pydantic import BaseModel

from iqana.shared.ports.agent_gateway import AgentExecution
from iqana.shared.ports.agent_results import AcceptanceThreshold, CriticStepResult, ReviewedAgentResult
from iqana.shared.domain.contracts import CriticManagerPort, ModelCallRunner

Request = TypeVar("Request")
Result = TypeVar("Result", bound=BaseModel)


class ReviewableAdapter(ABC):
    def __init__(self, call_runner: ModelCallRunner, critic_manager: CriticManagerPort):
        self.call_runner = call_runner
        self.critic_manager = critic_manager

    @abstractmethod
    def build_input(self, request: Request) -> dict:
        """Build model inputs from this agent's request."""

    @abstractmethod
    async def ask(self, payload: dict) -> AgentExecution[Result]:
        """Execute a model call using the adapter's transport."""

    def critic_view(self, request: Request):
        """What the Critic is shown as the agent's input. By default the request itself; an adapter
        returns `build_input(request)` when the Critic should review against exactly what the agent read."""
        return request

    def _rebuild(self, request: Request, previous_result: Result, step: CriticStepResult) -> dict:
        return dict(self.build_input(request),
                    previous_result=previous_result.model_dump(mode="json"),
                    revision=step.feedback or step.error or "")

    async def execute(self, request: Request, *, run_id: str, agent_name: str,
                      flavour: str, acceptance_threshold: AcceptanceThreshold = "good") -> ReviewedAgentResult:
        # TODO(refactor): replace this auxiliary UUID with the future step execution identity.
        auxiliar_step_id = str(uuid4())

        async def call(inputs: dict, attempt: int) -> Result:
            async def operation():
                return await self.ask(inputs)
            return await self.call_runner.execute(
                run_id=run_id, stage=agent_name, attempt=attempt, call_kind="agent",
                agent=agent_name, reviewed_step=True, operation=operation)

        started_at = datetime.now(timezone.utc)
        started = perf_counter()
        candidate = await call(dict(self.build_input(request), revision=""), 1)

        async def rebuild(_request, _previous_candidate, step: CriticStepResult) -> Result:
            nonlocal candidate
            inputs = self._rebuild(request, candidate, step)
            candidate = await call(inputs, step.attempt + 1)
            return candidate

        reviewed = await self.critic_manager.review(
            self.critic_view(request), candidate, auxiliar_step_id=auxiliar_step_id, run_id=run_id,
            agent_name=agent_name, flavour=flavour, acceptance_threshold=acceptance_threshold,
            rebuild=rebuild)
        return ReviewedAgentResult(reviewed.output, reviewed.critic_steps, started_at,
                                   round((perf_counter() - started) * 1000, 2))
