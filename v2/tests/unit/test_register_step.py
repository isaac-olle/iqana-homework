import unittest
from uuid import uuid4

from iqana.modules.step.application.registrar import RegisterStep, RegisterStepCommand
from tests.support import (MemorySteps, RecordingPublisher, contexter, failed_mixer, file_analyzer, mixer,
                           reporter)


class RegisterStepTest(unittest.IsolatedAsyncioTestCase):
    async def test_saves_each_kind_of_step_and_announces_it(self):
        steps, publisher, register, report_id = MemorySteps(), RecordingPublisher(), None, uuid4()
        register = RegisterStep(steps, publisher)
        results = [contexter(), file_analyzer(), mixer(), reporter(), failed_mixer()]
        ids = []
        for result in results:
            ids.append(uuid4())
            await register.execute(RegisterStepCommand(ids[-1], report_id, result))
        self.assertEqual([step.step_id for step in steps.saved], ids)
        self.assertEqual(steps.saved, publisher.published)
        self.assertEqual([(step.report_id, step.result.kind, step.result.status) for step in steps.saved],
                         [(report_id, "contexter", "completed"), (report_id, "file_analyzer", "completed"),
                          (report_id, "mixer", "completed"), (report_id, "reporter", "completed"),
                          (report_id, "mixer", "failed")])

    async def test_a_step_is_saved_before_it_is_announced(self):
        order = []

        class Steps:
            def save(self, step):
                order.append("saved")

        class Publisher:
            async def publish(self, step):
                order.append("published")

        await RegisterStep(Steps(), Publisher()).execute(RegisterStepCommand(uuid4(), uuid4(), reporter()))
        self.assertEqual(order, ["saved", "published"])

    async def test_a_step_is_immutable_once_registered(self):
        steps = MemorySteps()
        await RegisterStep(steps, RecordingPublisher()).execute(
            RegisterStepCommand(uuid4(), uuid4(), mixer()))
        with self.assertRaises(ValueError):
            steps.saved[0].step_id = uuid4()
