"""Keep the report up to date with the events published by the workflow."""
import asyncio
from weakref import WeakValueDictionary

from iqana.shared.events import (ContexterCompleted, Event, FileAnalysisCompleted, MixerCompleted,
                                 ReportRequested, ReporterCompleted, StepFailed)
from iqana.shared.domain.contracts import EventBus

from .opener import OpenReport, OpenReportCommand
from .recorder import RecordStep, RecordStepCommand

STEP_EVENTS = (ContexterCompleted, FileAnalysisCompleted, MixerCompleted, ReporterCompleted,
               StepFailed)


class ReportEventHandlers:
    """Handlers run concurrently, so the work on one report is serialized: each handler
    reads the report, changes it and saves it back."""

    def __init__(self, open_report: OpenReport, record_step: RecordStep):
        self.open_report = open_report
        self.record_step = record_step
        self._locks: WeakValueDictionary = WeakValueDictionary()

    def subscribe(self, event_bus: EventBus) -> None:
        event_bus.subscribe(ReportRequested, self.on_report_requested)
        for event_class in STEP_EVENTS:
            event_bus.subscribe(event_class, self.on_step_published)

    async def on_report_requested(self, event: ReportRequested) -> None:
        async with self._lock(event.report_id):
            await self.open_report.execute(OpenReportCommand(
                report_id=event.report_id, prompt=event.prompt, requested_at=event.occurred_at))

    async def on_step_published(self, event: Event) -> None:
        async with self._lock(event.report_id):
            await self.record_step.execute(RecordStepCommand(
                report_id=event.report_id, step=event.step))

    def _lock(self, report_id) -> asyncio.Lock:
        lock = self._locks.get(report_id)
        if lock is None:
            lock = self._locks[report_id] = asyncio.Lock()
        return lock
