from dataclasses import dataclass
from uuid import UUID

from iqana.shared.ports.sources import Context


@dataclass(frozen=True)
class AnalyzeFilesCommand:
    step_id: UUID
    report_id: UUID
    prompt: str
    context: Context
