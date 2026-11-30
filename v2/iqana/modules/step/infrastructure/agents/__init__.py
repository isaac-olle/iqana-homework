from iqana.shared.domain.contracts import AgentGateway
from iqana.shared.domain.contracts import ModelCallRunner, CriticManagerPort
from ...domain.contracts import ReportAgents
from .contexter_adapter import ContexterAdapter
from .mixer_adapter import MixerAdapter
from .reporter_adapter import ReporterAdapter


def build_agents(gateway: AgentGateway, data_catalog, call_runner: ModelCallRunner,
                 critic_manager: CriticManagerPort) -> ReportAgents:
    return ReportAgents(ContexterAdapter(gateway, data_catalog, call_runner, critic_manager),
                        MixerAdapter(gateway, call_runner, critic_manager),
                        ReporterAdapter(gateway, call_runner, critic_manager))
