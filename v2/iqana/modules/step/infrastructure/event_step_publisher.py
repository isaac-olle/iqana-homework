from iqana.shared.events import (ContexterCompleted, Event, FileAnalysisCompleted,
                                 MixerCompleted, ReporterCompleted, StepFailed)
from iqana.shared.domain.contracts import EventBus

from ..domain.step import Step

_COMPLETED_EVENTS: dict[str, type[Event]] = {
    "contexter": ContexterCompleted,
    "file_analyzer": FileAnalysisCompleted,
    "mixer": MixerCompleted,
    "reporter": ReporterCompleted,
}


class EventStepPublisher:
    """Translate a finished step into its workflow event and publish it on the bus."""

    def __init__(self, event_bus: EventBus):
        self.event_bus = event_bus

    async def publish(self, step: Step) -> None:
        primitives = step.to_primitives()
        event_class = (StepFailed if primitives["status"] == "failed"
                       else _COMPLETED_EVENTS[primitives["kind"]])
        await self.event_bus.publish(event_class(
            report_id=primitives["report_id"], step_id=primitives["step_id"], step=primitives))
