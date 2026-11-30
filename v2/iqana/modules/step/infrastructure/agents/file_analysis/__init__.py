from iqana.shared.domain.contracts import AgentGateway
from iqana.modules.step.domain.contracts import FileAnalysisAgents
from .data_analyzer_adapter import DataAnalyzerAdapter
from .insighter_adapter import InsighterAdapter


def build_file_analysis_agents(gateway: AgentGateway, call_runner, critic_manager,
                               validator) -> FileAnalysisAgents:
    return FileAnalysisAgents(InsighterAdapter(gateway, call_runner, critic_manager, validator),
                              DataAnalyzerAdapter(gateway, call_runner, critic_manager))
