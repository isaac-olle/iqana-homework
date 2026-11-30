"""EventStepPublisher turns finished steps into events on a real in-memory bus."""
import unittest
from uuid import uuid4

from iqana.modules.step.infrastructure.event_step_publisher import EventStepPublisher
from iqana.shared.events import (ContexterCompleted, FileAnalysisCompleted, MixerCompleted,
                                 ReporterCompleted, StepFailed)
from iqana.shared.infrastructure.in_memory_event_bus import InMemoryEventBus
from tests.support import contexter, failed_mixer, file_analyzer, mixer, reporter, step_for


class EventStepPublisherTest(unittest.IsolatedAsyncioTestCase):
    async def test_each_step_kind_publishes_its_event_and_a_failure_publishes_step_failed(self):
        bus, received = InMemoryEventBus(), []

        async def collect(event):
            received.append(event)

        for event_class in (ContexterCompleted, FileAnalysisCompleted, MixerCompleted,
                            ReporterCompleted, StepFailed):
            bus.subscribe(event_class, collect)
        publisher, report_id = EventStepPublisher(bus), uuid4()
        cases = [(contexter(), ContexterCompleted), (file_analyzer(), FileAnalysisCompleted),
                 (mixer(), MixerCompleted), (reporter(), ReporterCompleted),
                 (failed_mixer(), StepFailed)]
        for result, _ in cases:
            await publisher.publish(step_for(report_id, result))
        await bus.wait_idle()
        self.assertEqual(sorted(type(event).__name__ for event in received),
                         sorted(event_class.__name__ for _, event_class in cases))
        failed = next(event for event in received if isinstance(event, StepFailed))
        self.assertEqual((failed.step["error"], failed.step["kind"]), ("bad", "mixer"))
        self.assertEqual((failed.report_id, str(failed.report_id)), (report_id, failed.step["report_id"]))
