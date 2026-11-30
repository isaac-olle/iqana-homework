"""Exercise the full report flow with three local CSV sources and scripted model replies."""
from iqana.modules.step.infrastructure.agents.reviewer_adapter import ReportReviewer
import asyncio
import json
import time
from uuid import UUID, uuid4
from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from fastapi.testclient import TestClient

from iqana.api import create_app
from iqana.bootstrap import build_critic
from iqana.modules.step.infrastructure.agents.file_analysis import build_file_analysis_agents
from iqana.modules.step.infrastructure.catalog_evidence_asker import CatalogEvidenceAsker
from iqana.modules.step.domain_services.analyze_csv_file import AnalyzeCsvFile
from iqana.modules.step.infrastructure.file_analysis_output_validator import FileAnalysisOutputValidator
from iqana.modules.step.infrastructure.file_analyzer_adapter import FileAnalyzerAdapter
from iqana.modules.step.infrastructure.metrics import MetricCalculatorAdapter
from iqana.modules.step.infrastructure.swapper import CsvSwapper
from iqana.modules.step.infrastructure.agents import build_agents
from iqana.modules.step.infrastructure.async_job_runner import AsyncJobRunner
from iqana.shared.errors import ConfigurationError
from iqana.modules.text.application.submit_text import SubmitText
from iqana.modules.text.infrastructure.local_report_launcher import LocalReportLauncher
from iqana.modules.report.application.opener import OpenReport
from iqana.modules.report.application.recorder import RecordStep
from iqana.modules.report.domain.report import Report
from iqana.modules.report.infrastructure.file_run_archive import FileRunArchive
from iqana.modules.report.application.event_handlers import ReportEventHandlers
from iqana.modules.step.application.analyzer import AnalyzeFiles
from iqana.modules.step.application.contextualizer import Contextualize
from iqana.modules.step.application.registrar import RegisterStep
from iqana.modules.step.application.synthesizer import Synthesize
from iqana.modules.step.application.writer import WriteReport
from iqana.modules.step.domain.step import Step
from iqana.modules.step.application.event_handlers import StepEventHandlers
from iqana.modules.step.infrastructure.event_step_publisher import EventStepPublisher
from iqana.shared.events import ReportRequested, StepFailed
from iqana.shared.infrastructure.in_memory_event_bus import InMemoryEventBus
from iqana.shared.ports.agent_gateway import AgentExecution, ModelUsage
from iqana.shared.ports.sources import Catalog, Source
from iqana.shared.infrastructure.critic_manager import CriticManager
from iqana.modules.report.infrastructure.agent_call_runner import AgentCallRunner
from iqana.shared.infrastructure.critic_manager import CriticManager


class MemoryLibrary:
    def __init__(self, folder: Path):
        self.folder = folder
        self.sources = {
            f"source_{index}.csv": Source(
                name=f"source_{index}.csv", kind="daily", description=f"Source {index}",
                columns=(f"metric_{index}",), first=date(2024, 1, 1), last=date(2024, 1, 3),
                column_coverage={f"metric_{index}": (date(2024, 1, 1), date(2024, 1, 3))})
            for index in range(1, 4)
        }

    async def catalog(self):
        return Catalog("metric_1/2/3 are synthetic daily metrics.", self.sources, [])

    async def series(self, file, column, start=None, end=None):
        index = int(file.removeprefix("source_").removesuffix(".csv"))
        return {"file": file, "column": column, "points": [
            {"date": f"2024-01-0{day}", "value": float(day * index)} for day in range(1, 4)]}


class MemorySteps:
    """Stores step primitives and restores them like the Mongo repository does."""

    def __init__(self):
        self.documents = []

    def save(self, step):
        self.documents.append(step.to_primitives())

    def get(self, report_id, kind):
        document = next((item for item in self.documents
                         if item["report_id"] == str(report_id) and item["kind"] == kind), None)
        if document is None:
            return None
        ids = ("step_id", "report_id")
        return Step.model_validate({
            "step_id": document["step_id"], "report_id": document["report_id"],
            "result": {key: value for key, value in document.items() if key not in ids}})


class MemoryReportRepository:
    def __init__(self):
        self.items = {}

    def save(self, report):
        self.items[report.id] = Report.restore(report.to_document())

    def get(self, report_id):
        return self.items.get(report_id)


class MemoryReports:
    """Read side of the stored reports, as the API sees them."""

    def __init__(self, repository):
        self.repository = repository

    def get(self, run_id):
        report = self.repository.get(UUID(run_id))
        return None if report is None else report.to_document()

    def list_reports(self, limit=50):
        return [{"id": str(report.id), "status": report.status}
                for report in list(self.repository.items.values())[:limit]]


class MemoryMonitoring:
    def __init__(self):
        self.events = []

    def log(self, run_id, event, **data):
        self.events.append(dict(run_id=run_id, event=event, **data))

    def publish(self, events):
        self.events.extend({"run_id": event.run_id, "event": event.event_type,
                            "stage": event.stage} for event in events)

    def get_events(self, run_id):
        return [event for event in self.events if event["run_id"] == run_id]

    def get_agent_errors(self, run_id):
        return []

    def usage_summary(self, run_id):
        return {"run_id": run_id, "money_usd": 0.0, "time_ms": 1} if self.get_events(run_id) else None

    def usage_summaries(self, run_ids):
        return {run_id: self.usage_summary(run_id) for run_id in run_ids
                if self.usage_summary(run_id) is not None}


class ScriptedGateway:
    def __init__(self, fail_role=None):
        self.calls = []
        self.fail_role = fail_role

    async def run(self, request):
        role, schema, payload = request.name, request.output_type, request.payload
        self.calls.append((role, payload))
        if role == self.fail_role:
            raise RuntimeError(f"scripted {role} failure")
        if role == "critic":
            result = schema(rating="good", feedback="")
        elif role == "contexter":
            files = [dict(file=item["file"], columns=item["columns"], reason="test source")
                     for item in payload["catalog"]]
            result = schema(market_or_asset="BTC", interests=["daily metrics"],
                            objective=payload["prompt"], start="2024-01-01", end="2024-01-03",
                            files=files, missing_information=[])
        elif role == "insighter":
            result = schema(insights=[])
        elif role == "data_analyzer":
            if not payload["evidence"]:
                selected = payload["source"]
                requested_file = selected["file"]
                if requested_file == "source_1.csv":
                    requested_file = next(item["file"] for item in payload["catalog"]
                                          if item["file"] != requested_file)
                requested_source = next(item for item in payload["catalog"]
                                        if item["file"] == requested_file)
                result = schema(findings=[], evidence_requests=[dict(
                    file=requested_file, column=requested_source["columns"][0], operation="mean",
                    start="2024-01-01", end="2024-01-03")], missing_information=[])
            else:
                row = payload["evidence"][0]
                result = schema(findings=[dict(
                    observation="The daily metric changes across the observed period.",
                    observed_relationship="This source is analyzed independently in this file block.",
                    interpretation="The measured mean provides a baseline for this source's activity.",
                    hypothesis_and_limits="This synthetic series does not support a market-causality claim.",
                    evidence=[dict(file=row["file"], column=row["column"],
                                   operation=row["operation"], window=row["window"])])],
                    evidence_requests=[], missing_information=[])
        elif role == "mixer":
            # Synthesis cites verified evidence aggregated from all file blocks.
            rows = payload["evidence"]
            findings = []
            for row in rows:
                findings.append(dict(
                    observation="The measured daily value supports a per-source comparison.",
                    observed_relationship="The three synthetic sources have separate units and no cross-series relation is asserted.",
                    interpretation="The file analyses provide independent descriptive baselines.",
                    hypothesis_and_limits="No real-market or causal conclusion follows from synthetic data.",
                    evidence=[dict(file=row["file"], column=row["column"],
                                   operation=row["operation"], window=row["window"])]))
            result = schema(findings=findings, missing_information=[])
        elif role == "reporter":
            result = schema(text="Synthetic report generated from three independently analyzed file blocks.")
        else:
            raise AssertionError(f"Unexpected model role: {role}")
        return AgentExecution(result, "test-model", 1.0, 0.0, ModelUsage(requests=1))


class Wiring:
    def __init__(self, root, gateway):
        data_folder = root / "library" / "data"
        data_folder.mkdir(parents=True)
        for index in range(1, 4):
            (data_folder / f"source_{index}.csv").write_text(
                "timestamp,metric_{}\n01/01/24 00:00,1\n01/02/24 00:00,2\n01/03/24 00:00,3\n".format(index),
                encoding="utf-8")
        self.library = MemoryLibrary(root / "library")
        catalog = asyncio.run(self.library.catalog())
        self.monitoring = MemoryMonitoring()
        call_runner = AgentCallRunner(self.monitoring)
        critic_manager = CriticManager(ReportReviewer(build_critic(gateway, call_runner)))
        agents = build_agents(gateway, catalog, call_runner, critic_manager)
        validator = FileAnalysisOutputValidator()
        file_analyzer = FileAnalyzerAdapter(
            AnalyzeCsvFile(CsvSwapper(self.library.folder),
                           build_file_analysis_agents(gateway, call_runner, critic_manager, validator),
                           CatalogEvidenceAsker(MetricCalculatorAdapter(self.library.folder)),
                           validator),
            AsyncJobRunner(), catalog)
        self.steps, self.bus, self.failures = MemorySteps(), InMemoryEventBus(), []
        self.reports = MemoryReportRepository()
        register = RegisterStep(self.steps, EventStepPublisher(self.bus))
        self.outputs = root / "outputs"
        ReportEventHandlers(OpenReport(self.reports),
                            RecordStep(self.reports, self.monitoring,
                                       FileRunArchive(self.outputs, self.monitoring))).subscribe(self.bus)
        StepEventHandlers(Contextualize(agents.contexter, register),
                          AnalyzeFiles(file_analyzer, register),
                          Synthesize(agents.mixer, register),
                          WriteReport(agents.reporter, register), self.steps, register).subscribe(self.bus)

        async def on_failure(event):
            self.failures.append(event)

        self.bus.subscribe(StepFailed, on_failure)

    def app(self, root, ensure_workflow=None):
        async def ready():
            return None

        submit = SubmitText(LocalReportLauncher(self.bus, ensure_workflow or ready))
        (root / "report.html").write_text("ok", encoding="utf-8")
        return create_app(lambda: submit, root / "report.html", self.library,
                          MemoryReports(self.reports), self.monitoring)


def wait_for_report(client, report_id, timeout=10):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        response = client.get(f"/reports/{report_id}")
        if response.status_code == 200 and response.json()["status"] != "running":
            return response.json()
        time.sleep(0.02)
    raise AssertionError("The report did not finish.")


class ResearchReportTest(unittest.TestCase):
    def test_api_accepts_a_request_and_serves_the_report_when_the_steps_finish(self):
        gateway = ScriptedGateway()
        with TemporaryDirectory() as temp:
            root = Path(temp)
            wiring = Wiring(root, gateway)
            with TestClient(wiring.app(root)) as client:
                response = client.post("/reports", json={"prompt": "Analyze BTC from 2024-01-01 to 2024-01-03"})
                self.assertEqual(response.status_code, 202, response.text)
                accepted = response.json()
                self.assertEqual(accepted["status"], "running")
                report = wait_for_report(client, accepted["id"])
                self.assertEqual(report["id"], accepted["id"])
                self.assertEqual(report["status"], "completed")
                self.assertEqual(len(report["file_analyses"]), 3)
                # source_1 and source_2 request the same calculation; report evidence is deduplicated.
                self.assertEqual(len(report["evidence"]), 2)
                self.assertEqual(len([c for c in gateway.calls if c[0] == "data_analyzer"]), 6)
                self.assertTrue(all(source["findings"] and source["evidence"]
                                    for source in report["file_analyses"]))
                cross_file_evidence = next(source for source in report["file_analyses"]
                                           if source["file"] == "source_1.csv")["evidence"]
                self.assertEqual(cross_file_evidence[0]["file"], "source_2.csv")
                analyzer_payload = next(payload for role, payload in gateway.calls if role == "data_analyzer")
                self.assertEqual(len(analyzer_payload["catalog"]), 3)
                self.assertEqual(report["report"], "Synthetic report generated from three independently analyzed file blocks.")
                self.assertTrue(all("id" not in block and "report_id" not in block
                                    for block in report["file_analyses"]))
                self.assertEqual(len(client.get("/reports").json()["reports"]), 1)
                self.assertEqual(client.get(f"/reports/{report['id']}/events").status_code, 200)
                self.assertEqual(client.get(f"/reports/{report['id']}/usage").status_code, 200)
                self.assertEqual(len(client.get("/api/data/catalog").json()["files"]), 3)
                series = client.get("/api/data/series", params={
                    "file": "source_1.csv", "column": "metric_1"})
                self.assertEqual(series.status_code, 200)
                self.assertEqual(len(series.json()["points"]), 3)
                self.assertTrue(any(event["event"] == "run_completed" for event in wiring.monitoring.events))
            outputs = wiring.outputs / report["id"]
            self.assertEqual(sorted(path.name for path in outputs.iterdir()),
                             ["report.md", "run.json", "viewer.html"])
            self.assertIn(report["report"], (outputs / "report.md").read_text(encoding="utf-8"))
            archived = json.loads((outputs / "run.json").read_text(encoding="utf-8"))
            self.assertEqual(archived["report"]["status"], "completed")
            self.assertTrue(any(event["event"] == "run_completed" for event in archived["monitoring"]["events"]))

    def test_failed_report_is_served_with_error_details(self):
        with TemporaryDirectory() as temp:
            root = Path(temp)
            wiring = Wiring(root, ScriptedGateway("reporter"))
            with TestClient(wiring.app(root)) as client:
                response = client.post("/reports", json={"prompt": "Analyze BTC activity in 2024"})
                self.assertEqual(response.status_code, 202)
                report = wait_for_report(client, response.json()["id"])
            self.assertEqual(report["status"], "failed")
            self.assertIsNone(report["report"])
            errors = [error for step in report["steps"]["items"] for error in step.get("agent_errors", [])]
            self.assertTrue(any(error["event"] == "workflow_failed" and error["stage"] == "reporter"
                                for error in errors))
            failure = (wiring.outputs / report["id"] / "report.md").read_text(encoding="utf-8")
            self.assertIn("# The run failed", failure)
            self.assertIn("**reporter**", failure)

    def _run_choreography(self, gateway):
        async def publish(wiring):
            report_id = uuid4()
            await wiring.bus.publish(ReportRequested(report_id=report_id, prompt="Analyze BTC in January 2024"))
            await wiring.bus.wait_idle()
            return report_id

        with TemporaryDirectory() as temp:
            wiring = Wiring(Path(temp), gateway)
            report_id = asyncio.run(publish(wiring))
            return (report_id, wiring.steps, wiring.failures, wiring.reports.get(report_id),
                    wiring.monitoring)

    def test_report_is_generated_by_step_events(self):
        gateway = ScriptedGateway()
        report_id, steps, failures, stored, monitoring = self._run_choreography(gateway)
        self.assertEqual(failures, [])
        for role in ("mixer", "reporter"):
            payload = next(payload for name, payload in gateway.calls if name == role)
            self.assertEqual(payload["dictionary"], "metric_1/2/3 are synthetic daily metrics.", role)
        file_step = next(item for item in steps.documents if item["kind"] == "file_analyzer")
        self.assertEqual(file_step["dictionary"], "metric_1/2/3 are synthetic daily metrics.")
        contexter_calls = [event for event in monitoring.events
                           if event.get("stage") == "contexter" and event["event"] == "agent_call_completed"]
        self.assertEqual(len(contexter_calls), 2)  # the Contexter itself and its Critic
        report = stored.to_document()
        self.assertEqual(report["status"], "completed")
        self.assertEqual(report["id"], str(report_id))
        self.assertEqual(report["report"],
                         "Synthetic report generated from three independently analyzed file blocks.")
        self.assertEqual(len(report["file_analyses"]), 3)
        self.assertEqual(len(report["evidence"]), 2)
        self.assertTrue(report["synthesis"]["findings"])
        self.assertEqual(report["agent_errors"], [])
        self.assertEqual([item["kind"] for item in report["steps"]["items"]],
                         ["contexter", "file_analyzer", "mixer", "reporter"])
        self.assertEqual([event["event"] for event in monitoring.events
                          if event["event"].startswith("run_")], ["run_completed"])
        self.assertEqual([item["kind"] for item in steps.documents],
                         ["contexter", "file_analyzer", "mixer", "reporter"])
        self.assertTrue(all(item["report_id"] == str(report_id) and item["status"] == "completed"
                            for item in steps.documents))
        self.assertEqual(len({item["step_id"] for item in steps.documents}), 4)
        file_step = next(item for item in steps.documents if item["kind"] == "file_analyzer")
        self.assertEqual(len(file_step["file_analyses"]), 3)
        self.assertEqual(len(file_step["evidence"]), 2)
        self.assertEqual(steps.documents[-1]["result"]["text"],
                         "Synthetic report generated from three independently analyzed file blocks.")

    def test_failed_step_stops_the_choreography(self):
        _, steps, failures, stored, monitoring = self._run_choreography(ScriptedGateway("mixer"))
        self.assertEqual(stored.status, "failed")
        self.assertIsNone(stored.report)
        self.assertEqual([(error["event"], error["stage"]) for error in stored.to_document()["agent_errors"]],
                         [("workflow_failed", "mixer")])
        self.assertEqual([event["event"] for event in monitoring.events
                          if event["event"].startswith("run_")], ["run_failed"])
        self.assertEqual([item["kind"] for item in steps.documents],
                         ["contexter", "file_analyzer", "mixer"])
        self.assertEqual(steps.documents[-1]["status"], "failed")
        self.assertEqual([event.step["kind"] for event in failures], ["mixer"])
        self.assertIn("scripted mixer failure", failures[0].step["error"])

    def test_invalid_text_is_rejected_before_the_workflow_starts(self):
        async def unexpected():
            raise AssertionError("Invalid text reached the workflow")

        with TemporaryDirectory() as temp:
            root = Path(temp)
            wiring = Wiring(root, ScriptedGateway())
            with TestClient(wiring.app(root, unexpected)) as client:
                for prompt in ("", "   ", "x" * 16001):
                    with self.subTest(length=len(prompt)):
                        self.assertEqual(client.post("/reports", json={"prompt": prompt}).status_code, 422)

    def test_missing_configuration_is_reported_to_the_request(self):
        async def not_configured():
            raise ConfigurationError("Configura OPENAI_API_KEY per activar els agents.")

        with TemporaryDirectory() as temp:
            root = Path(temp)
            wiring = Wiring(root, ScriptedGateway())
            with TestClient(wiring.app(root, not_configured)) as client:
                response = client.post("/reports", json={"prompt": "Analyze BTC"})
            self.assertEqual(response.status_code, 503)
            self.assertEqual(wiring.reports.items, {})
