import json
import unittest
from datetime import datetime, timezone

from iqana.modules.step.domain.file_analysis_result import FileAnalysis
from iqana.modules.step.domain.inputs import ReportEvidence
from iqana.modules.step.domain.step_results import StepResults
from iqana.modules.step.domain.stepResults.data_analyzer_step_result import DataAnalyzerStepResult
from iqana.modules.step.domain.stepResults.insighter_step_result import InsighterStepResult
from iqana.modules.step.domain.stepResults.swapper_step_result import SwapperStepResult
from iqana.modules.step.infrastructure.agents.mixer_adapter import MixerAdapter, mixer_inputs
from iqana.modules.step.infrastructure.agents.reporter_adapter import ReporterAdapter
from iqana.modules.step.domain.inputs import ReportBrief
from iqana.shared.ports.agent_gateway import AgentExecution, ModelUsage
from iqana.shared.ports.agent_results import AnalyticalFinding, Findings, ReviewedAgentResult
from tests.support import CONTEXT

NOW = datetime(2026, 1, 1, tzinfo=timezone.utc)
ROW = {"file": "a.csv", "column": "x", "operation": "mean", "window": "2024", "value": 1.2345}
FINDING = AnalyticalFinding(
    observation="o", observed_relationship="r", interpretation="i", hypothesis_and_limits="h",
    evidence=[dict(file="a.csv", column="x", operation="mean", window="2024")])


def common(kind, **fields):
    return dict(file="a.csv", status="completed", started_at=NOW, finished_at=NOW, duration_ms=1,
                cost_usd=None, **fields)


def analysis():
    steps = StepResults()
    steps.add(SwapperStepResult(**common("swapper", chunks=[
        {"id": f"c{i}", "columns": {"x": {"mean": float(i)}}, "padding": "p" * 200} for i in range(60)])))
    steps.add(InsighterStepResult(**common("insighter", input={"chunks": ["p" * 200] * 60},
                                           result={"insights": [{"id": "i1"}]})))
    steps.add(DataAnalyzerStepResult(**common("data_analyzer", input={"evidence": [ROW] * 5},
                                                findings=[FINDING], evidence=[ROW],
                                                missing_information=["gap"])))
    return FileAnalysis(file="a.csv", steps=steps)


def evidence_request():
    return ReportEvidence("p", CONTEXT, [analysis()], [ROW], [], ["gap"], "metric definitions")


class CompactViewTest(unittest.TestCase):
    def test_per_file_view_keeps_only_findings_leads_and_gaps(self):
        view = mixer_inputs(evidence_request())
        self.assertEqual(set(view["sources"][0]), {"file", "findings", "insights", "missing_information"})
        self.assertEqual(view["sources"][0]["insights"], {"insights": [{"id": "i1"}]})
        self.assertEqual(view["sources"][0]["findings"][0]["observation"], "o")
        self.assertEqual(view["sources"][0]["missing_information"], ["gap"])
        self.assertEqual(view["dictionary"], "metric definitions")

    def test_every_measurement_appears_once_and_no_scan_data_is_sent(self):
        text = json.dumps(mixer_inputs(evidence_request()))
        self.assertEqual(text.count('"value": 1.2345'), 1)
        self.assertNotIn('"chunks"', text)
        self.assertNotIn("padding", text)
        self.assertNotIn('"steps"', text)

    def test_view_is_much_smaller_than_the_full_dump(self):
        request = evidence_request()
        full = len(json.dumps([source.model_dump(mode="json") for source in request.sources]))
        compact = len(json.dumps(mixer_inputs(request)["sources"]))
        self.assertLess(compact * 10, full)


class CriticViewTest(unittest.IsolatedAsyncioTestCase):
    async def run_adapter(self, adapter_class, request, output):
        seen = []

        class Gateway:
            async def run(self, agent_request):
                return AgentExecution(output, "m", 1.0, None, ModelUsage())

        class Runner:
            async def execute(self, *, operation, **kwargs):
                return (await operation()).output

        class RecordingCriticManager:
            async def review(self, request_seen, candidate, **kwargs):
                seen.append(request_seen)
                return ReviewedAgentResult(candidate, ())

        manager = RecordingCriticManager()
        adapter = adapter_class(Gateway(), Runner(), manager)
        await adapter.execute(request, run_id="r", agent_name=adapter.name, flavour=adapter.name)
        return adapter, seen[0]

    async def test_mixer_critic_reviews_the_json_the_mixer_read(self):
        request = evidence_request()
        adapter, seen = await self.run_adapter(
            MixerAdapter, request, Findings(findings=[], missing_information=[]))
        self.assertEqual(seen, adapter.build_input(request))
        self.assertIsInstance(seen, dict)

    async def test_reporter_critic_reviews_the_json_the_reporter_read(self):
        from iqana.modules.step.domain.stepResults.reporter_step_result import ReportDraft
        brief = ReportBrief(evidence_request(), Findings(findings=[], missing_information=[]), ["gap"])
        adapter, seen = await self.run_adapter(ReporterAdapter, brief, ReportDraft(text="done"))
        self.assertEqual(seen, adapter.build_input(brief))
        self.assertIn("synthesis", seen)
        self.assertNotIn('"chunks"', json.dumps(seen))


class RecordingMonitoring:
    """Keeps the call events the AgentCallRunner publishes."""

    def __init__(self):
        self.events = []

    def log(self, run_id, event, **data):
        pass

    def publish(self, events):
        self.events.extend(events)


class ScriptedGateway:
    def __init__(self, output):
        self.output = output

    async def run(self, request):
        return AgentExecution(self.output, "m", 1.0, None, ModelUsage())


class ApprovingCriticManager:
    async def review(self, request, candidate, **kwargs):
        return ReviewedAgentResult(candidate, ())


class ValidationThroughTheAdaptersTest(unittest.IsolatedAsyncioTestCase):
    """What the agent returns is checked before it becomes a completed step."""

    async def contextualize(self, context, gateway=None, monitoring=None):
        from iqana.modules.report.infrastructure.agent_call_runner import AgentCallRunner
        from iqana.modules.step.infrastructure.agents.contexter_adapter import ContexterAdapter
        from iqana.shared.ports.sources import Catalog, Source
        from datetime import date as day
        source = Source("a.csv", "daily", "source", ("x",), day(2024, 1, 1), day(2024, 1, 3),
                        {"x": (day(2024, 1, 1), day(2024, 1, 3))})
        adapter = ContexterAdapter(gateway or ScriptedGateway(context),
                                   Catalog("dictionary", {"a.csv": source}, []),
                                   AgentCallRunner(monitoring or RecordingMonitoring()),
                                   ApprovingCriticManager())
        return await adapter.contextualize("analyze", "run")

    async def test_a_context_that_selects_a_file_outside_the_catalog_fails_the_step(self):
        from iqana.shared.ports.sources import Selection
        good = CONTEXT.model_copy(update={"files": [Selection(file="a.csv", columns=["x"], reason="r")]})
        bad = CONTEXT.model_copy(update={"files": [Selection(file="missing.csv", columns=["x"], reason="r")]})
        self.assertEqual((await self.contextualize(good)).status, "completed")
        failed = await self.contextualize(bad)
        self.assertEqual(failed.status, "failed")
        self.assertIn("without duplicates", failed.error)

    async def test_the_contexters_own_model_call_is_recorded_in_the_monitoring(self):
        from iqana.shared.ports.sources import Selection
        good = CONTEXT.model_copy(update={"files": [Selection(file="a.csv", columns=["x"], reason="r")]})
        monitoring = RecordingMonitoring()
        step = await self.contextualize(good, monitoring=monitoring)
        self.assertEqual(step.status, "completed")
        self.assertEqual([(e.stage, e.call_kind, e.event_type) for e in monitoring.events],
                         [("contexter", "agent", "agent_call_started"),
                          ("contexter", "agent", "agent_call_completed")])

    async def test_a_contexter_model_failure_is_recorded_and_fails_the_step(self):
        class Unavailable:
            async def run(self, request):
                raise RuntimeError("model unavailable")

        monitoring = RecordingMonitoring()
        step = await self.contextualize(None, gateway=Unavailable(), monitoring=monitoring)
        self.assertEqual((step.status, step.error), ("failed", "model unavailable"))
        self.assertEqual([(e.stage, e.event_type) for e in monitoring.events],
                         [("contexter", "agent_call_started"), ("contexter", "agent_call_failed")])
        self.assertEqual(monitoring.events[-1].message, "model unavailable")

    async def mix(self, synthesis):
        evidence = evidence_request()
        adapter = MixerAdapter(ScriptedGateway(synthesis), type("Runner", (), {
            "execute": staticmethod(lambda **kw: _output(kw["operation"]))})(), ApprovingCriticManager())
        return await adapter.mix(evidence, "run")

    async def test_a_synthesis_citing_a_measurement_that_was_not_computed_fails_the_step(self):
        cited = Findings(findings=[FINDING], missing_information=[])
        uncited = Findings(findings=[AnalyticalFinding.model_validate(dict(FINDING.model_dump(), evidence=[
            dict(file="a.csv", column="x", operation="mean", window="2099")]))], missing_information=[])
        self.assertEqual((await self.mix(cited)).status, "completed")
        failed = await self.mix(uncited)
        self.assertEqual(failed.status, "failed")
        self.assertIn("does not match", failed.error)


async def _output(operation):
    return (await operation()).output
