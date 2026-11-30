from ...domain.contracts import AgentCallMonitoring, ReportRepository, RunArchive
from .command import RecordStepCommand


class RecordStep:
    """Record a finished step on its report; when the step ends the run, log it and archive the run."""

    def __init__(self, repository: ReportRepository, monitoring: AgentCallMonitoring, archive: RunArchive):
        self.repository = repository
        self.monitoring = monitoring
        self.archive = archive

    async def execute(self, command: RecordStepCommand) -> None:
        report = self.repository.get(command.report_id)
        if report is None:
            raise LookupError(f"Report {command.report_id} was never opened.")
        ended = report.record(command.step)
        self.repository.save(report)
        if ended:
            self.monitoring.log(str(command.report_id), f"run_{report.status}",
                                time_ms=report.total_duration_ms)
            self.archive.store(report)
