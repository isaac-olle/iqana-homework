"""Step result exports loaded on demand to avoid circular base-class imports."""
from importlib import import_module

_EXPORTS = {
    "ContexterStepResult": "contexter_step_result",
    "DataAnalyzerStepResult": "data_analyzer_step_result",
    "FileAnalyzerStepResult": "file_analyzer_step_result",
    "InsighterStepResult": "insighter_step_result",
    "MixerStepResult": "mixer_step_result",
    "ReporterStepResult": "reporter_step_result",
    "CriticStepResult": "critic_step_result",
    "AgentError": "agent_error",
    "WorkflowStepResult": "workflow_step_result",
    "SwapperStepResult": "swapper_step_result",
}
__all__ = list(_EXPORTS)


def __getattr__(name):
    if name not in _EXPORTS:
        raise AttributeError(name)
    value = getattr(import_module(f"{__name__}.{_EXPORTS[name]}"), name)
    globals()[name] = value
    return value
