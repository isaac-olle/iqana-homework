"""Review candidates and ask the owning adapter to rebuild rejected inputs."""
from collections.abc import Awaitable, Callable

from pydantic import BaseModel

from iqana.shared.ports.agent_results import AcceptanceThreshold, CriticStepResult, ReviewedAgentResult, ReviewFailed
from iqana.shared.domain.contracts import Reviewer


class CriticManager:
    def __init__(self, critic: Reviewer, max_retries: int = 4):
        if max_retries < 0:
            raise ValueError("max_retries must be non-negative")
        self.critic = critic
        self.max_retries = max_retries
        # TODO(refactor): replace auxiliar_step_id with the future step execution identity.
        # Report run_id cannot key retries: files and agents execute concurrently.
        self.retries: dict[str, int] = {}

    async def review(self, request, candidate: BaseModel, *, auxiliar_step_id: str,
                     run_id: str, agent_name: str, flavour: str,
                     acceptance_threshold: AcceptanceThreshold,
                     rebuild: Callable[[object, BaseModel, CriticStepResult], Awaitable[BaseModel]]) -> ReviewedAgentResult:
        if auxiliar_step_id in self.retries:
            raise ValueError("auxiliar_step_id already has an active review")
        self.retries[auxiliar_step_id] = 0
        critic_steps = []
        try:
            while True:
                attempt = self.retries[auxiliar_step_id] + 1

                step_execution = await self.critic.review(
                    request, candidate, agent_name, flavour, acceptance_threshold, attempt, run_id)
                step = step_execution.output
                critic_steps.append(step)
                if step.status == "completed" and step.approved:
                    return ReviewedAgentResult(candidate, tuple(critic_steps))
                self.retries[auxiliar_step_id] += 1
                if self.retries[auxiliar_step_id] > self.max_retries:
                    raise ReviewFailed(f"{agent_name}: {step.feedback or step.error or 'Critic rejected the result'}")
                candidate = await rebuild(request, candidate, step)
        finally:
            self.retries.pop(auxiliar_step_id, None)
