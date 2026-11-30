from pydantic import BaseModel, ConfigDict, computed_field

from .step_results import StepResults
from .stepResults.data_analyzer_step_result import DataAnalyzerStepResult
from .stepResults.insighter_step_result import InsighterStepResult
from .stepResults.swapper_step_result import SwapperStepResult
from .stepResults.insighter_step_result import NO_INSIGHTS
from iqana.shared.ports.agent_results import AnalyticalFinding


class FileAnalysis(BaseModel):
    model_config = ConfigDict(frozen=True)
    file: str
    steps: StepResults

    @computed_field
    @property
    def insights(self) -> dict:
        result = self.steps.get("insighter", self.file)
        return result.result if isinstance(result, InsighterStepResult) and result.result else dict(NO_INSIGHTS)

    @computed_field
    @property
    def scan_chunks(self) -> list[dict]:
        result = self.steps.get("swapper", self.file)
        return result.chunks if isinstance(result, SwapperStepResult) else []

    @computed_field
    @property
    def findings(self) -> list[AnalyticalFinding]:
        result = self.steps.get("data_analyzer", self.file)
        return result.findings if isinstance(result, DataAnalyzerStepResult) else []

    @computed_field
    @property
    def evidence(self) -> list[dict]:
        result = self.steps.get("data_analyzer", self.file)
        return result.evidence if isinstance(result, DataAnalyzerStepResult) else []

    @computed_field
    @property
    def missing_information(self) -> list[str]:
        return list(dict.fromkeys(gap for step in self.steps for gap in getattr(step, "missing_information", [])))

    @computed_field
    @property
    def discovery_gaps(self) -> list[str]:
        result = self.steps.get("insighter", self.file)
        return result.missing_information if isinstance(result, InsighterStepResult) else []

    @computed_field
    @property
    def reviews(self) -> list[dict]:
        return [dict(stage=step.kind, reviewed_step=True, **review.model_dump())
                for step in self.steps for review in step.critic_steps]
