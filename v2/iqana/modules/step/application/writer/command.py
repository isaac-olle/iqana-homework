from dataclasses import dataclass
from uuid import UUID

from ...domain.inputs import ReportBrief


@dataclass(frozen=True)
class WriteReportCommand:
    step_id: UUID
    report_id: UUID
    brief: ReportBrief
