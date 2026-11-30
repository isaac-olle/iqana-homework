"""Workflow choreography: each handler reacts to the previous step's event."""
import logging
from datetime import datetime, timezone
from uuid import uuid4

from iqana.shared.events import (ContexterCompleted, FileAnalysisCompleted, MixerCompleted,
                                 ReportRequested)
from iqana.shared.ports.agent_results import Findings
from iqana.shared.domain.contracts import EventBus
from iqana.shared.ports.sources import Context

from .analyzer import AnalyzeFiles, AnalyzeFilesCommand
from .contextualizer import Contextualize, ContextualizeCommand
from ..domain.inputs import ReportBrief, ReportEvidence
from .synthesizer import Synthesize, SynthesizeCommand
from .registrar import RegisterStep, RegisterStepCommand
from .writer import WriteReport, WriteReportCommand
from ..domain.contracts import StepRepository
from ..domain.information_gaps import consolidate_information_gaps
from ..domain.stepResults.contexter_step_result import ContexterStepResult
from ..domain.stepResults.file_analyzer_step_result import FileAnalyzerStepResult
from ..domain.stepResults.mixer_step_result import MixerStepResult
from ..domain.stepResults.reporter_step_result import ReporterStepResult

logger = logging.getLogger(__name__)


class StepEventHandlers:
    """Translate bus events into typed commands.

    Every step ends in a recorded result. A step that fails publishes `StepFailed`, which no handler here
    listens to, so nothing starts after it. If anything goes wrong while a handler prepares or runs its
    step, including errors the agents did not turn into a failed result themselves, the handler records
    that step as failed and publishes it the same way, and the report module marks the report as failed."""

    def __init__(self, contextualize: Contextualize, analyze_files: AnalyzeFiles,
                 synthesize: Synthesize, write_report: WriteReport, steps: StepRepository,
                 register_step: RegisterStep):
        self.contextualize = contextualize
        self.analyze_files = analyze_files
        self.synthesize = synthesize
        self.write_report = write_report
        self.steps = steps
        self.register_step = register_step

    def subscribe(self, event_bus: EventBus) -> None:
        event_bus.subscribe(ReportRequested, self.on_report_requested)
        event_bus.subscribe(ContexterCompleted, self.on_contexter_completed)
        event_bus.subscribe(FileAnalysisCompleted, self.on_file_analysis_completed)
        event_bus.subscribe(MixerCompleted, self.on_mixer_completed)

    async def on_report_requested(self, event: ReportRequested) -> None:
        async def run():
            await self.contextualize.execute(ContextualizeCommand(
                step_id=uuid4(), report_id=event.report_id, prompt=event.prompt))
        await self._guard("contexter", event.report_id, run)

    async def on_contexter_completed(self, event: ContexterCompleted) -> None:
        async def run():
            await self.analyze_files.execute(AnalyzeFilesCommand(
                step_id=uuid4(), report_id=event.report_id, prompt=event.step["input"]["prompt"],
                context=Context.model_validate(event.step["result"])))
        await self._guard("file_analyzer", event.report_id, run)

    async def on_file_analysis_completed(self, event: FileAnalysisCompleted) -> None:
        async def run():
            await self.synthesize.execute(SynthesizeCommand(
                step_id=uuid4(), report_id=event.report_id,
                evidence=_evidence(FileAnalyzerStepResult.model_validate(_result(event.step)))))
        await self._guard("mixer", event.report_id, run)

    async def on_mixer_completed(self, event: MixerCompleted) -> None:
        async def run():
            analysis_step = self.steps.get(event.report_id, "file_analyzer")
            if analysis_step is None:
                raise LookupError(f"Report {event.report_id} has no file analysis step.")
            evidence = _evidence(analysis_step.result)
            synthesis = Findings.model_validate(event.step["result"])
            gaps = consolidate_information_gaps([*evidence.missing_information,
                                                 *synthesis.missing_information])
            await self.write_report.execute(WriteReportCommand(
                step_id=uuid4(), report_id=event.report_id,
                brief=ReportBrief(evidence, synthesis, gaps)))
        await self._guard("reporter", event.report_id, run)

    async def _guard(self, kind: str, report_id, run) -> None:
        try:
            await run()
        except Exception as exc:
            logger.exception("The %s step of report %s failed", kind, report_id)
            await self._record_failure(kind, report_id, exc)

    async def _record_failure(self, kind: str, report_id, exc: Exception) -> None:
        try:
            await self.register_step.execute(RegisterStepCommand(
                uuid4(), report_id, _failed_result(kind, str(exc) or type(exc).__name__)))
        except Exception:
            # With the step store unavailable nothing can be recorded: the log is the only trace.
            logger.exception("Could not record the failure of the %s step of report %s", kind, report_id)


def _failed_result(kind: str, error: str):
    if kind == "contexter":
        return ContexterStepResult.new_failed(error=error, catalog=None, input={}, critic_steps=[],
                                              execution=None)
    if kind == "file_analyzer":
        return FileAnalyzerStepResult.new_failed(prompt="", error=error,
                                                 started_at=datetime.now(timezone.utc), duration_ms=0)
    if kind == "mixer":
        return MixerStepResult.new_failed(error=error, input={})
    return ReporterStepResult.new_failed(error=error, input={})


def _result(step: dict) -> dict:
    return {key: value for key, value in step.items() if key not in ("step_id", "report_id")}


def _evidence(step: FileAnalyzerStepResult) -> ReportEvidence:
    return ReportEvidence(step.input["prompt"], step.context, step.file_analyses, step.evidence,
                          step.data_quality, step.missing_information, step.dictionary)
