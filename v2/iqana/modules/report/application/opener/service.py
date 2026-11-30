from ...domain.contracts import ReportRepository
from ...domain.report import Report
from .command import OpenReportCommand


class OpenReport:
    """Make a requested report visible as `running` before any step has finished."""

    def __init__(self, repository: ReportRepository):
        self.repository = repository

    async def execute(self, command: OpenReportCommand) -> None:
        if self.repository.get(command.report_id) is None:
            self.repository.save(Report.open(
                command.report_id, command.prompt, command.requested_at))
