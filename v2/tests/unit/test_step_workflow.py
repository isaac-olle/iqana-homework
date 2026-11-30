"""The step module's use cases and the choreography that connects them, with fakes of their contracts."""
import unittest
from uuid import uuid4

from iqana.modules.step.application.analyzer import AnalyzeFiles, AnalyzeFilesCommand
from iqana.modules.step.application.contextualizer import Contextualize, ContextualizeCommand
from iqana.modules.step.application.event_handlers import StepEventHandlers
from iqana.modules.step.application.registrar import RegisterStep
from iqana.modules.step.application.synthesizer import Synthesize, SynthesizeCommand
from iqana.modules.step.application.writer import WriteReport, WriteReportCommand
from iqana.modules.step.domain.inputs import ReportBrief, ReportEvidence
from iqana.shared.events import (ContexterCompleted, FileAnalysisCompleted, MixerCompleted,
                                 ReportRequested, ReporterCompleted, StepFailed)
from tests.support import (CONTEXT, FakeBus, MemoryReports, MemorySteps, RecordingArchive, RecordingMonitoring,
                           RecordingPublisher, contexter, failed_mixer, file_analyzer, mixer, reporter)

EVENTS = {"contexter": ContexterCompleted, "file_analyzer": FileAnalysisCompleted,
          "mixer": MixerCompleted, "reporter": ReporterCompleted}


class Agent:
    """Records what it was asked and answers with a prepared step result."""

    def __init__(self, result):
        self.result, self.calls = result, []

    async def contextualize(self, prompt, run_id):
        self.calls.append((prompt, run_id))
        return self.result

    async def analyze(self, prompt, context, run_id):
        self.calls.append((prompt, context, run_id))
        return self.result

    async def mix(self, evidence, run_id):
        self.calls.append((evidence, run_id))
        return self.result

    async def report(self, brief, run_id):
        self.calls.append((brief, run_id))
        return self.result


class WorkflowCase(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.steps, self.publisher = MemorySteps(), RecordingPublisher()
        self.register = RegisterStep(self.steps, self.publisher)
        self.agents = {"contexter": Agent(contexter()), "file_analyzer": Agent(file_analyzer()),
                       "mixer": Agent(mixer()), "reporter": Agent(reporter())}
        self.report_id = uuid4()

    def handlers(self):
        return StepEventHandlers(
            Contextualize(self.agents["contexter"], self.register),
            AnalyzeFiles(self.agents["file_analyzer"], self.register),
            Synthesize(self.agents["mixer"], self.register),
            WriteReport(self.agents["reporter"], self.register), self.steps, self.register)

    def event_of(self, step):
        """The event the bus would deliver for a published step."""
        primitives = step.to_primitives()
        event_class = StepFailed if step.result.status == "failed" else EVENTS[step.result.kind]
        return event_class(report_id=step.report_id, step_id=step.step_id, step=primitives)


class UseCaseTest(WorkflowCase):
    async def test_each_use_case_runs_its_agent_and_registers_the_step_under_the_given_id(self):
        run_id, step_id = str(self.report_id), uuid4()
        evidence = ReportEvidence("p", CONTEXT, [], [], [], [], "dictionary")
        await Contextualize(self.agents["contexter"], self.register).execute(
            ContextualizeCommand(step_id, self.report_id, "analyze"))
        await AnalyzeFiles(self.agents["file_analyzer"], self.register).execute(
            AnalyzeFilesCommand(step_id, self.report_id, "analyze", CONTEXT))
        await Synthesize(self.agents["mixer"], self.register).execute(
            SynthesizeCommand(step_id, self.report_id, evidence))
        await WriteReport(self.agents["reporter"], self.register).execute(
            WriteReportCommand(step_id, self.report_id, ReportBrief(evidence, mixer().result, [])))
        self.assertEqual(self.agents["contexter"].calls, [("analyze", run_id)])
        self.assertEqual(self.agents["file_analyzer"].calls, [("analyze", CONTEXT, run_id)])
        self.assertEqual(self.agents["mixer"].calls, [(evidence, run_id)])
        self.assertEqual([call[1] for call in self.agents["reporter"].calls], [run_id])
        self.assertEqual([(step.step_id, step.report_id, step.result.kind) for step in self.steps.saved],
                         [(step_id, self.report_id, kind)
                          for kind in ("contexter", "file_analyzer", "mixer", "reporter")])
        self.assertEqual(self.steps.saved, self.publisher.published)


class ChoreographyTest(WorkflowCase):
    def test_each_step_listens_to_the_previous_event_and_nothing_follows_a_failure(self):
        bus = FakeBus()
        self.handlers().subscribe(bus)
        self.assertEqual(set(bus.subscriptions),
                         {ReportRequested, ContexterCompleted, FileAnalysisCompleted, MixerCompleted})
        self.assertNotIn(StepFailed, bus.subscriptions)
        self.assertNotIn(ReporterCompleted, bus.subscriptions)

    async def walk(self, handlers):
        await handlers.on_report_requested(ReportRequested(report_id=self.report_id, prompt="analyze"))
        await handlers.on_contexter_completed(self.event_of(self.publisher.published[-1]))
        await handlers.on_file_analysis_completed(self.event_of(self.publisher.published[-1]))
        await handlers.on_mixer_completed(self.event_of(self.publisher.published[-1]))

    async def test_each_result_reaches_the_next_step(self):
        await self.walk(self.handlers())
        self.assertEqual([step.result.kind for step in self.publisher.published],
                         ["contexter", "file_analyzer", "mixer", "reporter"])
        self.assertEqual(len({step.step_id for step in self.publisher.published}), 4)
        self.assertEqual({step.report_id for step in self.publisher.published}, {self.report_id})
        run_id = str(self.report_id)
        self.assertEqual(self.agents["contexter"].calls, [("analyze", run_id)])
        # the request comes from the Contexter's input and the context from its result
        self.assertEqual(self.agents["file_analyzer"].calls, [("p", CONTEXT, run_id)])
        evidence, mixer_run = self.agents["mixer"].calls[0]
        self.assertEqual((evidence.prompt, evidence.context, evidence.dictionary), ("p", CONTEXT, "metric definitions"))
        self.assertEqual(evidence.missing_information, ["a"])  # gaps repeated by the analyzer count once
        brief, reporter_run = self.agents["reporter"].calls[0]
        self.assertEqual((mixer_run, reporter_run), (run_id, run_id))
        self.assertEqual((brief.evidence.prompt, brief.evidence.dictionary), ("p", "metric definitions"))
        self.assertEqual(brief.synthesis, mixer().result)
        self.assertEqual(brief.missing_information, ["a"])

    async def test_a_failed_step_is_published_as_a_failure_and_the_chain_stops(self):
        self.agents["mixer"] = Agent(failed_mixer())
        handlers = self.handlers()
        await handlers.on_report_requested(ReportRequested(report_id=self.report_id, prompt="analyze"))
        await handlers.on_contexter_completed(self.event_of(self.publisher.published[-1]))
        await handlers.on_file_analysis_completed(self.event_of(self.publisher.published[-1]))
        failure = self.event_of(self.publisher.published[-1])
        self.assertIsInstance(failure, StepFailed)
        self.assertEqual(failure.step["error"], "bad")
        bus = FakeBus()
        handlers.subscribe(bus)
        self.assertNotIn(StepFailed, bus.subscriptions)  # no handler reacts to it
        self.assertEqual(self.agents["reporter"].calls, [])


class FailureTest(WorkflowCase):
    """A step that cannot finish is recorded as failed and announced, so the report can fail too."""

    async def logged(self, call):
        """Run a handler call that must log the failure it records (and keep the log out of the output)."""
        with self.assertLogs("iqana.modules.step.application.event_handlers", level="ERROR"):
            await call

    async def failures_after(self, kind):
        failed = [step for step in self.publisher.published if step.result.status == "failed"]
        self.assertEqual([step.result.kind for step in failed], [kind])
        return failed[0]

    async def test_an_agent_that_raises_unexpectedly_fails_its_step(self):
        class Exploding:
            async def contextualize(self, prompt, run_id):
                raise RuntimeError("the model client crashed")

        handlers = self.handlers()
        handlers.contextualize = Contextualize(Exploding(), self.register)
        await self.logged(handlers.on_report_requested(ReportRequested(report_id=self.report_id, prompt="analyze")))
        step = await self.failures_after("contexter")
        self.assertEqual((step.report_id, step.result.error), (self.report_id, "the model client crashed"))
        self.assertEqual(self.steps.saved, [step])

    async def test_an_event_that_cannot_be_used_fails_the_step_it_was_meant_to_start(self):
        handlers = self.handlers()
        broken = ContexterCompleted(report_id=self.report_id, step_id=uuid4(), step={"input": {}, "result": {}})
        await self.logged(handlers.on_contexter_completed(broken))
        step = await self.failures_after("file_analyzer")
        self.assertEqual(self.agents["file_analyzer"].calls, [])
        self.assertTrue(step.result.error)

    async def test_the_reporter_fails_when_the_file_analysis_is_missing(self):
        from iqana.modules.step.application.registrar import RegisterStepCommand
        await self.register.execute(RegisterStepCommand(uuid4(), self.report_id, mixer()))
        await self.logged(self.handlers().on_mixer_completed(self.event_of(self.publisher.published[-1])))
        step = await self.failures_after("reporter")
        self.assertIn("no file analysis step", step.result.error)
        self.assertEqual(self.agents["reporter"].calls, [])

    async def test_a_failure_that_cannot_be_recorded_does_not_break_the_handler(self):
        class DownSteps:
            def save(self, step):
                raise ConnectionError("step store is down")

        handlers = self.handlers()
        handlers.contextualize = Contextualize(self.agents["contexter"], RegisterStep(DownSteps(), self.publisher))
        handlers.register_step = RegisterStep(DownSteps(), self.publisher)
        await self.logged(handlers.on_report_requested(ReportRequested(report_id=self.report_id, prompt="analyze")))
        self.assertEqual(self.publisher.published, [])

    async def test_the_failure_reaches_the_report_and_marks_it_failed(self):
        from iqana.modules.report.application.event_handlers import ReportEventHandlers
        from iqana.modules.report.application.opener import OpenReport
        from iqana.modules.report.application.recorder import RecordStep
        reports = MemoryReports()
        report_handlers = ReportEventHandlers(OpenReport(reports),
                                              RecordStep(reports, RecordingMonitoring(), RecordingArchive()))
        await report_handlers.on_report_requested(ReportRequested(report_id=self.report_id, prompt="analyze"))
        from iqana.modules.step.application.registrar import RegisterStepCommand
        await self.register.execute(RegisterStepCommand(uuid4(), self.report_id, mixer()))
        await self.logged(self.handlers().on_mixer_completed(self.event_of(self.publisher.published[-1])))
        failure = self.event_of(self.publisher.published[-1])
        self.assertIsInstance(failure, StepFailed)
        await report_handlers.on_step_published(failure)
        document = reports.document(self.report_id)
        self.assertEqual(document["status"], "failed")
        self.assertEqual([(e["event"], e["stage"]) for e in document["agent_errors"]],
                         [("workflow_failed", "reporter")])
