"""Builders shared by the unit and integration tests."""
from datetime import date, datetime, timedelta, timezone
from uuid import uuid4

from iqana.modules.report.domain.report import Report

from iqana.modules.step.domain.step import Step
from iqana.modules.step.domain.stepResults.contexter_step_result import ContexterStepResult
from iqana.modules.step.domain.stepResults.file_analyzer_step_result import FileAnalyzerStepResult
from iqana.modules.step.domain.stepResults.mixer_step_result import MixerStepResult
from iqana.modules.step.domain.stepResults.reporter_step_result import ReportDraft, ReporterStepResult
from iqana.shared.ports.agent_results import Findings, ReviewedAgentResult
from iqana.shared.ports.sources import Catalog, Context

NOW = datetime(2026, 1, 1, tzinfo=timezone.utc)
LATER = NOW + timedelta(seconds=1)
CONTEXT = Context(market_or_asset="BTC", interests=[], objective="o", start=date(2024, 1, 1),
                  end=date(2024, 1, 3), files=[], missing_information=["nothing to analyze"])


def contexter():
    return ContexterStepResult.new_succeeded(
        context=CONTEXT, catalog=Catalog("", {}, []), input={"prompt": "p"}, critic_steps=[],
        execution=ReviewedAgentResult(CONTEXT, (), NOW, 1.0))


def file_analyzer(gaps=("a", "a"), dictionary="metric definitions"):
    return FileAnalyzerStepResult.new_succeeded(
        prompt="p", context=CONTEXT, file_analyses=[], gaps=list(gaps), data_quality=[],
        dictionary=dictionary, started_at=NOW, duration_ms=1)


def mixer(missing_information=()):
    return MixerStepResult(
        status="completed", result=Findings(findings=[], missing_information=list(missing_information)),
        missing_information=list(missing_information),
        started_at=NOW, finished_at=LATER, duration_ms=1, cost_usd=None)


def reporter(text="done"):
    return ReporterStepResult(status="completed", result=ReportDraft(text=text),
                              started_at=NOW, finished_at=LATER, duration_ms=1, cost_usd=None)


def failed_contexter(error="bad"):
    return ContexterStepResult.new_failed(error=error, catalog=None, input={"prompt": "p"},
                                          critic_steps=[], execution=None)


def failed_file_analyzer(error="bad"):
    return FileAnalyzerStepResult.new_failed(prompt="p", error=error, started_at=NOW, duration_ms=1)


def failed_mixer(error="bad"):
    return MixerStepResult.new_failed(error=error, input={"prompt": "p"})


def step_for(report_id, result):
    """A finished step recorded for `report_id`, as the primitives the events carry."""
    return Step.create(step_id=uuid4(), report_id=report_id, result=result)


def primitives(result, report_id):
    return step_for(report_id, result).to_primitives()


class MemorySteps:
    """In-memory step repository."""

    def __init__(self):
        self.saved = []

    def save(self, step):
        self.saved.append(step)

    def get(self, report_id, kind):
        return next((step for step in self.saved
                     if step.report_id == report_id and step.result.kind == kind), None)


class RecordingPublisher:
    def __init__(self):
        self.published = []

    async def publish(self, step):
        self.published.append(step)


class MemoryReports:
    """Stores what the repository would persist, so every read goes through a stored document."""

    def __init__(self):
        self.items = {}

    def save(self, report):
        self.items[report.id] = Report.restore(report.to_document())

    def get(self, report_id):
        return self.items.get(report_id)

    def document(self, report_id):
        return self.items[report_id].to_document()


class RecordingMonitoring:
    def __init__(self):
        self.logged = []

    def log(self, run_id, event, **data):
        self.logged.append((run_id, event, data))

    def publish(self, events):
        pass


class RecordingArchive:
    """Keeps the id and status of every run it is asked to archive."""

    def __init__(self):
        self.stored = []

    def store(self, report):
        self.stored.append((report.id, report.status))


class FakeBus:
    def __init__(self):
        self.subscriptions = {}

    def subscribe(self, event_class, handler):
        self.subscriptions.setdefault(event_class, []).append(handler)
