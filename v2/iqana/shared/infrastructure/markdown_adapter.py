from pathlib import Path
from inspect import getfile
from typing import Generic

from iqana.shared.ports.agent_gateway import AgentExecution, AgentRequest, T
from iqana.shared.domain.contracts import AgentGateway


class MarkdownAdapter(Generic[T]):
    name: str
    output_type: type[T]

    def __init__(self, gateway: AgentGateway):
        self.gateway = gateway

    async def ask(self, payload: dict) -> AgentExecution[T]:
        path = Path(getfile(type(self))).with_name("prompts") / f"{self.name}.md"
        instructions = path.read_text(encoding="utf-8")
        return await self.gateway.run(AgentRequest(self.name, instructions, payload, self.output_type))
