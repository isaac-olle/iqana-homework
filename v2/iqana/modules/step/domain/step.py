from typing import Annotated, Literal, Union
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from iqana.shared.ports.agent_results import CriticStepResult  # noqa: F401 resolves StepResult forward references
from .stepResults.contexter_step_result import ContexterStepResult
from .stepResults.file_analyzer_step_result import FileAnalyzerStepResult
from .stepResults.mixer_step_result import MixerStepResult
from .stepResults.reporter_step_result import ReporterStepResult

StepKind = Literal["contexter", "file_analyzer", "mixer", "reporter"]
StepOutcome = Annotated[
    Union[ContexterStepResult, FileAnalyzerStepResult, MixerStepResult, ReporterStepResult],
    Field(discriminator="kind"),
]


class Step(BaseModel):
    """One finished execution of a report workflow step, identified by `step_id`.

    Create it with `Step.create`. The typed result already enforces its own invariants
    (status, timings, cost, error); the aggregate adds the identity and the report link.
    """

    model_config = ConfigDict(frozen=True)

    step_id: UUID
    report_id: UUID
    result: StepOutcome

    @classmethod
    def create(cls, *, step_id: UUID, report_id: UUID, result: StepOutcome) -> "Step":
        return cls(step_id=step_id, report_id=report_id, result=result)

    def to_primitives(self) -> dict:
        """JSON-safe representation for infrastructure adapters."""
        return {"step_id": str(self.step_id), "report_id": str(self.report_id),
                **self.result.to_primitives()}
