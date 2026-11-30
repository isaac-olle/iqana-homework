"""Evaluate report-stage requests independently of agent prompt construction."""
from typing import Any

from pydantic import BaseModel, TypeAdapter

from iqana.shared.ports.agent_gateway import AgentExecution
from iqana.shared.ports.agent_results import AcceptanceThreshold, CriticStepResult
from iqana.shared.domain.contracts import Critic


REQUEST_JSON = TypeAdapter(Any)


class ReportReviewer:
    name = "critic"

    def __init__(self, critic: Critic):
        self.critic = critic

    async def review(self, request, candidate: BaseModel, agent_name: str, flavour: str,
                     acceptance_threshold: AcceptanceThreshold, attempt: int, run_id: str) -> AgentExecution[CriticStepResult]:
        inputs = REQUEST_JSON.dump_python(request, mode="json")
        return await self.critic.review(agent_name, flavour, inputs, candidate,
                                        acceptance_threshold, attempt, run_id)
