from dataclasses import dataclass
from uuid import UUID


@dataclass(frozen=True)
class RecordStepCommand:
    report_id: UUID
    step: dict
