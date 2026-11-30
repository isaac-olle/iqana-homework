"""The Mongo adapters against a real MongoDB."""
import asyncio
import time
import unittest
from uuid import uuid4

from iqana.modules.report.domain.report import Report
from iqana.modules.report.infrastructure.agent_call_runner import AgentCallRunner
from iqana.modules.report.infrastructure.mongo_monitoring_repository import MongoMonitoringRepository
from iqana.modules.report.infrastructure.mongo_report_queries import MongoReportQueries
from iqana.modules.report.infrastructure.mongo_report_repository import MongoReportRepository
from iqana.modules.step.infrastructure.mongo_step_repository import MongoStepRepository
from iqana.shared.ports.agent_gateway import AgentExecution, ModelUsage
from tests.integration.mongo_support import MONGO_URI, MongoTestCase
from tests.support import (NOW, contexter, failed_mixer, file_analyzer, mixer, primitives, reporter,
                           step_for)


def opened(prompt="request"):
    return Report.open(uuid4(), prompt, NOW)


class MongoReportRepositoryTest(MongoTestCase):
    def test_saves_and_restores_a_report_and_keeps_one_document_per_report(self):
        repository = self.track(MongoReportRepository(MONGO_URI, self.database))
        report = opened()
        repository.save(report)
        report.record(primitives(contexter(), report.id))
        repository.save(report)
        self.assertEqual(repository.get(report.id), report)
        self.assertEqual(self.raw("reports").count_documents({}), 1)

    def test_created_at_is_set_once(self):
        repository = self.track(MongoReportRepository(MONGO_URI, self.database))
        report = opened()
        repository.save(report)
        created = self.raw("reports").find_one({"_id": str(report.id)})["created_at"]
        time.sleep(0.01)
        report.record(primitives(mixer(), report.id))
        repository.save(report)
        self.assertEqual(self.raw("reports").find_one({"_id": str(report.id)})["created_at"], created)

    def test_unknown_report_and_documents_of_an_older_shape_are_not_restored(self):
        repository = self.track(MongoReportRepository(MONGO_URI, self.database))
        self.assertIsNone(repository.get(uuid4()))
        legacy = uuid4()
        self.raw("reports").insert_one({"_id": str(legacy), "status": "completed"})
        self.assertIsNone(repository.get(legacy))


class MongoReportQueriesTest(MongoTestCase):
    def setUp(self):
        super().setUp()
        self.repository = self.track(MongoReportRepository(MONGO_URI, self.database))
        self.queries = self.track(MongoReportQueries(MONGO_URI, self.database))

    def test_get_returns_the_public_document_only(self):
        report = opened("hello")
        report.record(primitives(contexter(), report.id))
        self.repository.save(report)
        document = self.queries.get(str(report.id))
        self.assertEqual((document["id"], document["prompt"], document["status"]),
                         (str(report.id), "hello", "running"))
        self.assertTrue({"_id", "created_at", "_projection"}.isdisjoint(document))
        self.assertIsNone(self.queries.get(str(uuid4())))

    def test_history_lists_newest_first_with_context_and_error_count(self):
        first, second = opened("first"), opened("second")
        first.record(primitives(contexter(), first.id))
        second.record(primitives(failed_mixer(), second.id))
        self.repository.save(first)
        time.sleep(0.01)
        self.repository.save(second)
        listed = self.queries.list_reports()
        self.assertEqual([item["id"] for item in listed], [str(second.id), str(first.id)])
        self.assertEqual([item["status"] for item in listed], ["failed", "running"])
        self.assertEqual(listed[1]["market_or_asset"], "BTC")
        self.assertEqual(listed[0]["agent_error_count"], 1)
        self.assertEqual(listed[1]["agent_error_count"], 0)
        self.assertEqual(len(self.queries.list_reports(limit=1)), 1)


class MongoStepRepositoryTest(MongoTestCase):
    def test_saves_and_restores_a_step_and_keeps_one_document_per_step(self):
        repository = self.track(MongoStepRepository(MONGO_URI, self.database))
        step = step_for(uuid4(), file_analyzer())
        repository.save(step)
        repository.save(step)
        self.assertEqual(repository.get(step.report_id, "file_analyzer"), step)
        self.assertEqual(self.raw("steps").count_documents({}), 1)

    def test_unknown_step_is_none(self):
        repository = self.track(MongoStepRepository(MONGO_URI, self.database))
        repository.save(step_for(uuid4(), reporter()))
        self.assertIsNone(repository.get(uuid4(), "reporter"))


class MongoMonitoringRepositoryTest(MongoTestCase):
    def execute(self, runner, run_id, operation, attempt=1):
        return asyncio.run(runner.execute(
            run_id=run_id, stage="mixer", attempt=attempt, call_kind="agent", agent="mixer",
            reviewed_step=True, operation=operation))

    def test_records_model_calls_run_totals_and_failures(self):
        monitoring = self.track(MongoMonitoringRepository(MONGO_URI, self.database))
        runner, run_id = AgentCallRunner(monitoring), str(uuid4())

        async def succeeds():
            return AgentExecution("out", "test-model", 4.0, .01, ModelUsage(requests=1, input=2, total=2))

        async def fails():
            raise RuntimeError("boom")

        self.assertEqual(self.execute(runner, run_id, succeeds), "out")
        with self.assertRaises(RuntimeError):
            self.execute(runner, run_id, fails, attempt=2)
        monitoring.log(run_id, "run_completed", time_ms=123.0)

        self.assertEqual([event["event"] for event in monitoring.get_events(run_id)],
                         ["agent_call_started", "agent_call_completed", "agent_call_started",
                          "agent_call_failed", "run_completed"])
        summary = monitoring.usage_summary(run_id)
        self.assertEqual((summary["status"], summary["total_time_ms"], summary["model_calls"]),
                         ("run_completed", 123.0, 1))
        self.assertEqual((summary["money_usd"], summary["token_totals"]["input"]), (.01, 2))
        self.assertEqual(summary["stages"]["mixer"]["calls"], 1)
        errors = monitoring.get_agent_errors(run_id)
        self.assertEqual([(e["event"], e["stage"], e["attempt"], e["message"]) for e in errors],
                         [("agent_call_failed", "mixer", 2, "boom")])

    def test_unknown_run_has_no_usage_and_summaries_cover_only_known_runs(self):
        monitoring = self.track(MongoMonitoringRepository(MONGO_URI, self.database))
        known = str(uuid4())
        monitoring.log(known, "run_failed", time_ms=5.0)
        self.assertIsNone(monitoring.usage_summary(str(uuid4())))
        self.assertEqual(set(monitoring.usage_summaries([known, str(uuid4())])), {known})
        self.assertEqual(monitoring.usage_summaries([]), {})


if __name__ == "__main__":
    unittest.main()
