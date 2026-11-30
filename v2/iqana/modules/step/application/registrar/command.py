from dataclasses import dataclass
from uuid import UUID

from ...domain.step import StepOutcome


@dataclass(frozen=True)
class RegisterStepCommand:
    step_id: UUID
    report_id: UUID
    result: StepOutcome
