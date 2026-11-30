"""The report module: use cases and event handlers, with the report rules exercised through them."""
import unittest
from uuid import uuid4

from iqana.modules.report.application.event_handlers import ReportEventHandlers
from iqana.modules.report.application.opener import OpenReport, OpenReportCommand
from iqana.modules.report.application.recorder import RecordStep, RecordStepCommand
from iqana.shared.events import (ContexterCompleted, FileAnalysisCompleted, MixerCompleted,
                                 ReportRequested, ReporterCompleted, StepFailed)
from tests.support import (NOW, FakeBus, MemoryReports, RecordingArchive, RecordingMonitoring, contexter,
                           failed_mixer, file_analyzer, mixer, primitives, reporter)


class ReportFlow(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.reports, self.monitoring, self.report_id = MemoryReports(), RecordingMonitoring(), uuid4()
        self.archive = RecordingArchive()
        self.record = RecordStep(self.reports, self.monitoring, self.archive)

    async def open(self, prompt="prompt"):
        await OpenReport(self.reports).execute(OpenReportCommand(self.report_id, prompt, NOW))

    async def feed(self, *results):
        for result in results:
            await self.record.execute(RecordStepCommand(self.report_id, primitives(result, self.report_id)))
        return self.reports.document(self.report_id)


class OpenReportTest(ReportFlow):
    async def test_a_requested_report_starts_running_and_is_not_overwritten(self):
        await self.open("first")
        await self.open("second")
        document = self.reports.document(self.report_id)
        self.assertEqual((document["prompt"], document["status"]), ("first", "running"))
        self.assertIsNone(document["report"])
        self.assertIsNone(document["total_duration_ms"])


class RecordStepTest(ReportFlow):
    async def test_the_steps_complete_the_report_the_api_serves(self):
        await self.open()
        document = await self.feed(contexter(), file_analyzer(), mixer(), reporter())
        self.assertEqual((document["status"], document["report"]), ("completed", "done"))
        self.assertEqual([item["kind"] for item in document["steps"]["items"]],
                         ["contexter", "file_analyzer", "mixer", "reporter"])
        self.assertEqual(document["synthesis"], {"findings": [], "missing_information": []})
        self.assertEqual(document["total_duration_ms"], 1000)
        self.assertEqual(document["agent_errors"], [])
        self.assertEqual(document["id"], str(self.report_id))

    async def test_a_running_report_has_no_report_text_and_no_duration(self):
        await self.open()
        document = await self.feed(contexter(), file_analyzer())
        self.assertEqual((document["status"], document["report"], document["total_duration_ms"]),
                         ("running", None, None))

    async def test_a_step_recorded_twice_counts_once(self):
        await self.open()
        published = primitives(mixer(), self.report_id)
        for _ in range(2):
            await self.record.execute(RecordStepCommand(self.report_id, published))
        self.assertEqual(len(self.reports.document(self.report_id)["steps"]["items"]), 1)

    async def test_a_failed_step_fails_the_report_and_reports_its_error_once(self):
        await self.open()
        document = await self.feed(contexter(), failed_mixer())
        self.assertEqual(document["status"], "failed")
        self.assertEqual([(e["event"], e["stage"], e["message"]) for e in document["agent_errors"]],
                         [("workflow_failed", "mixer", "bad")])
        self.assertEqual(document["steps"]["items"][1]["agent_errors"], document["agent_errors"])
        # the document is stored and read again for every step: the failure must not be added twice
        self.assertEqual(len(self.reports.document(self.report_id)["agent_errors"]), 1)

    async def test_gaps_raised_by_several_steps_are_listed_once(self):
        await self.open()
        document = await self.feed(
            file_analyzer(gaps=["Glassnode coverage ends on 2025-11-11.", "Glassnode coverage ends on 2025-11-11."]),
            mixer(missing_information=[
                "glassnode coverage ends on 2025-11-11; 2025-11-12 through 2025-12-31 is missing."]))
        self.assertEqual(len(document["missing_information"]), 1)
        self.assertIn("2025-12-31", document["missing_information"][0])

    async def test_the_end_of_the_run_is_logged_once(self):
        await self.open()
        await self.feed(contexter(), file_analyzer(), mixer())
        self.assertEqual(self.monitoring.logged, [])
        done = primitives(reporter(), self.report_id)
        for _ in range(2):
            await self.record.execute(RecordStepCommand(self.report_id, done))
        self.assertEqual(self.monitoring.logged,
                         [(str(self.report_id), "run_completed", {"time_ms": 1000})])

    async def test_a_failed_run_is_logged_as_failed_with_its_duration(self):
        await self.open()
        await self.feed(failed_mixer())
        self.assertEqual([(run_id, event) for run_id, event, _ in self.monitoring.logged],
                         [(str(self.report_id), "run_failed")])
        self.assertGreater(self.monitoring.logged[0][2]["time_ms"], 0)

    async def test_a_finished_run_is_archived_once_and_a_running_one_is_not(self):
        await self.open()
        await self.feed(contexter(), file_analyzer(), mixer())
        self.assertEqual(self.archive.stored, [])
        await self.feed(reporter(), reporter())
        self.assertEqual(self.archive.stored, [(self.report_id, "completed")])

    async def test_a_failed_run_is_archived_and_later_steps_do_not_archive_it_again(self):
        await self.open()
        await self.feed(failed_mixer(), reporter())
        self.assertEqual(self.archive.stored, [(self.report_id, "failed")])

    async def test_a_step_for_a_report_that_was_never_opened_is_rejected(self):
        with self.assertRaises(LookupError):
            await self.feed(mixer())


class ReportEventHandlersTest(ReportFlow):
    def handlers(self):
        return ReportEventHandlers(OpenReport(self.reports), self.record)

    def test_it_listens_to_the_request_and_to_every_step_event(self):
        bus = FakeBus()
        self.handlers().subscribe(bus)
        self.assertEqual(set(bus.subscriptions), {ReportRequested, ContexterCompleted, FileAnalysisCompleted,
                                                  MixerCompleted, ReporterCompleted, StepFailed})

    async def test_the_request_opens_the_report_and_a_step_event_records_the_step(self):
        handlers = self.handlers()
        await handlers.on_report_requested(ReportRequested(report_id=self.report_id, prompt="hello"))
        self.assertEqual(self.reports.document(self.report_id)["prompt"], "hello")
        published = primitives(contexter(), self.report_id)
        await handlers.on_step_published(ContexterCompleted(
            report_id=self.report_id, step_id=published["step_id"], step=published))
        self.assertEqual([item["kind"] for item in self.reports.document(self.report_id)["steps"]["items"]],
                         ["contexter"])
