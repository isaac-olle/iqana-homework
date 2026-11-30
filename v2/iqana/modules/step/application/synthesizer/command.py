from dataclasses import dataclass
from uuid import UUID

from ...domain.inputs import ReportEvidence


@dataclass(frozen=True)
class SynthesizeCommand:
    step_id: UUID
    report_id: UUID
    evidence: ReportEvidence
