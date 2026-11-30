from ...domain.contracts import Mixer
from ..registrar import RegisterStep, RegisterStepCommand
from .command import SynthesizeCommand


class Synthesize:
    def __init__(self, mixer: Mixer, register_step: RegisterStep):
        self.mixer = mixer
        self.register_step = register_step

    async def execute(self, command: SynthesizeCommand) -> None:
        result = await self.mixer.mix(command.evidence, str(command.report_id))
        await self.register_step.execute(RegisterStepCommand(
            step_id=command.step_id, report_id=command.report_id, result=result))
