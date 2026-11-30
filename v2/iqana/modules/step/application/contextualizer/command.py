from dataclasses import dataclass
from uuid import UUID


@dataclass(frozen=True)
class ContextualizeCommand:
    step_id: UUID
    report_id: UUID
    prompt: str
