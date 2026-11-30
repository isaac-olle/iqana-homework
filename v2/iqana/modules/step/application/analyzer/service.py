from ...domain.contracts import FileAnalyzer
from ..registrar import RegisterStep, RegisterStepCommand
from .command import AnalyzeFilesCommand


class AnalyzeFiles:
    def __init__(self, file_analyzer: FileAnalyzer, register_step: RegisterStep):
        self.file_analyzer = file_analyzer
        self.register_step = register_step

    async def execute(self, command: AnalyzeFilesCommand) -> None:
        result = await self.file_analyzer.analyze(command.prompt, command.context,
                                                  str(command.report_id))
        await self.register_step.execute(RegisterStepCommand(
            step_id=command.step_id, report_id=command.report_id, result=result))
