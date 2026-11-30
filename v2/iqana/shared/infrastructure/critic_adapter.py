from collections.abc import Mapping

from datetime import datetime, timezone
from time import perf_counter

from pydantic import BaseModel

from iqana.shared.ports.agent_gateway import AgentExecution, AgentRequest
from iqana.shared.domain.contracts import AgentGateway
from iqana.shared.ports.agent_results import AcceptanceThreshold, CriticStepResult, Review
from iqana.shared.domain.contracts import ModelCallRunner


class CriticAdapter:
    """Shared critic execution with module-owned stage instructions."""

    name = "critic"
    output_type = Review

    def __init__(self, gateway: AgentGateway, general_prompt: str,
                 flavors: Mapping[str, str], call_runner: ModelCallRunner):
        self.gateway = gateway
        self.general_prompt = general_prompt
        self.flavors = dict(flavors)
        self.call_runner = call_runner

    async def review(self, stage: str, flavor: str, inputs: dict,
                     candidate: BaseModel, acceptance_threshold: AcceptanceThreshold,
                     attempt: int, run_id: str) -> AgentExecution[CriticStepResult]:
        started_at = datetime.now(timezone.utc)
        started_counter = perf_counter()
        flavor_instructions = self.flavors.get(flavor)
        if flavor_instructions is None:
            raise ValueError(f"No Critic flavor is registered with identifier {flavor!r}.")
        instructions = f"{self.general_prompt.strip()}\n\n{flavor_instructions.strip()}"
        payload = dict(stage=stage, inputs=inputs, candidate=candidate.model_dump(mode="json"))
        execution: AgentExecution[Review] | None = None

        async def operation():
            nonlocal execution
            execution = await self.gateway.run(
                AgentRequest(self.name, instructions, payload, self.output_type))
            return execution

        review = await self.call_runner.execute(
            run_id=run_id, stage=stage, attempt=attempt, call_kind="critic", agent=self.name,
            reviewed_step=True, operation=operation)
        rating_order = {"poor": 0, "acceptable": 1, "good": 2}
        approved = rating_order[review.rating] >= rating_order[acceptance_threshold]
        feedback = review.feedback
        if not approved and not feedback.strip():
            feedback = (f"The overall critic rating was {review.rating!r}, below this stage's "
                        f"acceptance threshold {acceptance_threshold!r}. Address the material gaps.")
        result = CriticStepResult(
            status="completed", started_at=started_at, finished_at=datetime.now(timezone.utc),
            duration_ms=round((perf_counter() - started_counter) * 1000, 2),
            cost_usd=execution.money_usd, attempt=attempt, rating=review.rating,
            acceptance_threshold=acceptance_threshold, approved=approved, feedback=feedback or None)
        return AgentExecution(result, execution.model, result.duration_ms, execution.money_usd,
                              execution.usage, started_at, started_counter)
