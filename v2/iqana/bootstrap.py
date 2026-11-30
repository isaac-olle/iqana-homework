import asyncio
import os
from pathlib import Path

from .modules.step.infrastructure.agents.file_analysis.critic_flavors import (
    critic_flavors as file_analysis_critic_flavors,
)
from .modules.step.infrastructure.agents.critic_flavors import (
    critic_flavors as report_critic_flavors,
)
from .shared.errors import ConfigurationError
from .modules.step.infrastructure.agents import build_agents
from .modules.step.infrastructure.agents.reviewer_adapter import ReportReviewer
from .modules.step.infrastructure.csv_library import CsvLibrary
from .modules.step.infrastructure.metrics import MetricCalculatorAdapter
from .modules.step.infrastructure.swapper import CsvSwapper
from .modules.step.infrastructure.agents.file_analysis import build_file_analysis_agents
from .modules.step.infrastructure.async_job_runner import AsyncJobRunner
from .modules.report.application.opener import OpenReport
from .modules.report.application.recorder import RecordStep
from .modules.report.application.event_handlers import ReportEventHandlers
from .modules.report.infrastructure.file_run_archive import FileRunArchive
from .modules.report.infrastructure.mongo_report_queries import MongoReportQueries
from .modules.report.infrastructure.mongo_report_repository import MongoReportRepository
from .modules.report.infrastructure.mongo_monitoring_repository import MongoMonitoringRepository
from .modules.step.domain_services.analyze_csv_file import AnalyzeCsvFile
from .modules.step.infrastructure.file_analysis_output_validator import FileAnalysisOutputValidator
from .modules.step.infrastructure.file_analyzer_adapter import FileAnalyzerAdapter
from .modules.report.infrastructure.agent_call_runner import AgentCallRunner
from .modules.step.infrastructure.catalog_evidence_asker import CatalogEvidenceAsker
from .modules.step.application.analyzer import AnalyzeFiles
from .modules.step.application.contextualizer import Contextualize
from .modules.step.application.registrar import RegisterStep
from .modules.step.application.synthesizer import Synthesize
from .modules.step.application.writer import WriteReport
from .modules.step.application.event_handlers import StepEventHandlers
from .modules.step.infrastructure.event_step_publisher import EventStepPublisher
from .modules.step.infrastructure.mongo_step_repository import MongoStepRepository
from .shared.infrastructure.in_memory_event_bus import InMemoryEventBus
from .shared.infrastructure.critic_manager import CriticManager
from .shared.infrastructure.critic_adapter import CriticAdapter
from .modules.text.application.submit_text import SubmitText
from .modules.text.infrastructure.local_report_launcher import LocalReportLauncher
from .shared.infrastructure.agents_sdk_gateway import AgentsSDKGateway, model_pricing

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_LIBRARY = ROOT.parent / "v1" / "Iqana_Software_Engineer_Take-Home"
source_library_cache: CsvLibrary | None = None
report_queries_cache: MongoReportQueries | None = None
monitoring_repository_cache: MongoMonitoringRepository | None = None
step_repository_cache: MongoStepRepository | None = None
event_bus_cache: InMemoryEventBus | None = None
event_workflow_built = False
event_workflow_lock = asyncio.Lock()


def build_critic(gateway, call_runner):
    flavors = {**report_critic_flavors(), **file_analysis_critic_flavors()}
    general_prompt = Path(__file__).parent / "shared" / "infrastructure" / "prompts" / "critic.md"
    return CriticAdapter(gateway, general_prompt.read_text(encoding="utf-8"), flavors, call_runner)


async def build_step_agents():
    """Build the step agents and the file analyzer shared by every workflow entry point."""
    if not os.getenv("OPENAI_API_KEY"):
        raise ConfigurationError("Configura OPENAI_API_KEY per activar els agents.")
    library = build_data_library()
    data_catalog = await library.catalog()
    gateway = AgentsSDKGateway(os.getenv("OPENAI_MODEL") or "gpt-4.1-mini",
                               model_pricing(os.getenv("OPENAI_MODEL_PRICING")))
    call_runner = AgentCallRunner(build_monitoring_repository())
    critic = build_critic(gateway, call_runner)
    critic_manager = CriticManager(ReportReviewer(critic))
    agents = build_agents(gateway, data_catalog, call_runner, critic_manager)
    validator = FileAnalysisOutputValidator()
    analyze_csv_file = AnalyzeCsvFile(
        CsvSwapper(library.folder),
        build_file_analysis_agents(gateway, call_runner, critic_manager, validator),
        CatalogEvidenceAsker(MetricCalculatorAdapter(library.folder)),
        validator)
    file_analyzer = FileAnalyzerAdapter(analyze_csv_file, AsyncJobRunner(), data_catalog)
    return agents, file_analyzer


def build_report_event_handlers() -> ReportEventHandlers:
    """Wire the report event handlers and subscribe them to the bus."""
    repository = MongoReportRepository(
        os.getenv("MONGO_URI", "mongodb://localhost:27017"),
        os.getenv("MONGO_DATABASE", "iqana"))
    monitoring = build_monitoring_repository()
    archive = FileRunArchive(Path(os.getenv("IQANA_OUTPUTS") or ROOT / "outputs"), monitoring)
    handlers = ReportEventHandlers(OpenReport(repository), RecordStep(repository, monitoring, archive))
    handlers.subscribe(build_event_bus())
    return handlers


async def build_step_handlers() -> StepEventHandlers:
    """Wire the event-driven workflow and subscribe it to the bus."""
    agents, file_analyzer = await build_step_agents()
    register_step = build_register_step()
    handlers = StepEventHandlers(
        Contextualize(agents.contexter, register_step),
        AnalyzeFiles(file_analyzer, register_step),
        Synthesize(agents.mixer, register_step),
        WriteReport(agents.reporter, register_step),
        build_step_repository(), register_step)
    handlers.subscribe(build_event_bus())
    return handlers


async def build_event_workflow() -> None:
    """Subscribe the report handlers before the steps so a report is open when its first step ends."""
    build_report_event_handlers()
    await build_step_handlers()


async def ensure_event_workflow() -> None:
    """Build the event workflow on the first report request, so a missing API key is
    reported to that request instead of stopping the server at startup."""
    global event_workflow_built
    async with event_workflow_lock:
        if not event_workflow_built:
            await build_event_workflow()
            event_workflow_built = True


def build_submit_text() -> SubmitText:
    return SubmitText(LocalReportLauncher(build_event_bus(), ensure_event_workflow))


def build_data_library() -> CsvLibrary:
    global source_library_cache
    if source_library_cache is None:
        source_library_cache = CsvLibrary(Path(os.environ.get("IQANA_LIBRARY") or DEFAULT_LIBRARY))
    return source_library_cache


def build_report_queries() -> MongoReportQueries:
    global report_queries_cache
    if report_queries_cache is None:
        report_queries_cache = MongoReportQueries(
            os.getenv("MONGO_URI", "mongodb://localhost:27017"),
            os.getenv("MONGO_DATABASE", "iqana"))
    return report_queries_cache


def build_monitoring_repository() -> MongoMonitoringRepository:
    global monitoring_repository_cache
    if monitoring_repository_cache is None:
        pricing = model_pricing(os.getenv("OPENAI_MODEL_PRICING"))
        monitoring_repository_cache = MongoMonitoringRepository(
            os.getenv("MONGO_URI", "mongodb://localhost:27017"),
            os.getenv("MONGO_DATABASE", "iqana"), pricing=pricing)
    return monitoring_repository_cache


def build_event_bus() -> InMemoryEventBus:
    global event_bus_cache
    if event_bus_cache is None:
        event_bus_cache = InMemoryEventBus()
    return event_bus_cache


def build_step_repository() -> MongoStepRepository:
    global step_repository_cache
    if step_repository_cache is None:
        step_repository_cache = MongoStepRepository(
            os.getenv("MONGO_URI", "mongodb://localhost:27017"),
            os.getenv("MONGO_DATABASE", "iqana"))
    return step_repository_cache


def build_register_step() -> RegisterStep:
    return RegisterStep(build_step_repository(), EventStepPublisher(build_event_bus()))
