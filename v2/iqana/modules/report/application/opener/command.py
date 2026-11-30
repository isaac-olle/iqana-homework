from dataclasses import dataclass
from datetime import datetime
from uuid import UUID


@dataclass(frozen=True)
class OpenReportCommand:
    report_id: UUID
    prompt: str
    requested_at: datetime
