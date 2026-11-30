from ...domain.contracts import Reporter
from ..registrar import RegisterStep, RegisterStepCommand
from .command import WriteReportCommand


class WriteReport:
    def __init__(self, reporter: Reporter, register_step: RegisterStep):
        self.reporter = reporter
        self.register_step = register_step

    async def execute(self, command: WriteReportCommand) -> None:
        result = await self.reporter.report(command.brief, str(command.report_id))
        await self.register_step.execute(RegisterStepCommand(
            step_id=command.step_id, report_id=command.report_id, result=result))
