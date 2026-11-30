from typing import Annotated, Union

from pydantic import BaseModel, ConfigDict, Field

from iqana.shared.ports.agent_results import CriticStepResult  # noqa: F401 resolves StepResult forward references
from .step_result import StepResult
from .stepResults.contexter_step_result import ContexterStepResult
from .stepResults.data_analyzer_step_result import DataAnalyzerStepResult
from .stepResults.insighter_step_result import InsighterStepResult
from .stepResults.mixer_step_result import MixerStepResult
from .stepResults.reporter_step_result import ReporterStepResult
from .stepResults.workflow_step_result import WorkflowStepResult
from .stepResults.swapper_step_result import SwapperStepResult

StepResultValue = Annotated[
    Union[ContexterStepResult, DataAnalyzerStepResult, InsighterStepResult, SwapperStepResult,
          MixerStepResult, ReporterStepResult, WorkflowStepResult],
    Field(discriminator="kind"),
]


class StepResults(BaseModel):
    """Value object that owns report step results and their lookup rules."""

    model_config = ConfigDict(validate_assignment=True)

    items: list[StepResultValue] = Field(default_factory=list)

    def contains(self, kind: str, file: str | None = None) -> bool:
        return any(step.kind == kind and step.file == file for step in self.items)

    def get(self, kind: str, file: str | None = None) -> StepResultValue | None:
        return next((step for step in self.items
                     if step.kind == kind and step.file == file), None)

    def get_all(self, kind: str) -> list[StepResultValue]:
        return [step for step in self.items if step.kind == kind]

    def add(self, step: StepResult) -> None:
        if step.status not in {"completed", "failed"}:
            raise ValueError("Only finished step results can be added.")
        if self.contains(step.kind, step.file):
            raise ValueError(f"Step result {step.kind!r} for {step.file!r} already exists.")
        self.items.append(step)

    def __iter__(self):
        return iter(self.items)
