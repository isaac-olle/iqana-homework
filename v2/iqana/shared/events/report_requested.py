from typing import Literal
from uuid import UUID

from .event import Event


class ReportRequested(Event):
    event_type: Literal["report_requested"] = "report_requested"
    report_id: UUID
    prompt: str
