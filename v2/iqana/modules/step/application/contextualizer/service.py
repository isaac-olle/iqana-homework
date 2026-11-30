from ...domain.contracts import Contexter
from ..registrar import RegisterStep, RegisterStepCommand
from .command import ContextualizeCommand


class Contextualize:
    def __init__(self, contexter: Contexter, register_step: RegisterStep):
        self.contexter = contexter
        self.register_step = register_step

    async def execute(self, command: ContextualizeCommand) -> None:
        result = await self.contexter.contextualize(command.prompt, str(command.report_id))
        await self.register_step.execute(RegisterStepCommand(
            step_id=command.step_id, report_id=command.report_id, result=result))
