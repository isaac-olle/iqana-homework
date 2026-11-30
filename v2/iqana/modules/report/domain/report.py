"""The report as the API serves it, built from the steps that ran for it."""
from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field

from .step_records import FileAnalyzerRecord, MixerRecord, ReporterRecord, parse_step_record
from .steps import Steps

ReportStatus = Literal["running", "completed", "failed"]


class Report(BaseModel):
    """Aggregate of the report module. Its own state is small; gaps, errors, evidence,
    synthesis and duration are read from the steps, so they cannot drift from them."""

    id: UUID
    prompt: str
    requested_at: datetime
    status: ReportStatus = "running"
    steps: Steps = Field(default_factory=Steps)
    data_quality: list[dict] = Field(default_factory=list)
    report: str | None = None

    @classmethod
    def open(cls, report_id: UUID, prompt: str, requested_at: datetime) -> "Report":
        return cls(id=report_id, prompt=prompt, requested_at=requested_at)

    def record(self, step: dict) -> bool:
        """Record a finished step published for this report. Recording it again is a no-op.

        Returns True only when this step ended the run (completed or failed)."""
        record = parse_step_record(step)
        steps = self.steps.add(record)
        if steps is self.steps:
            return False
        self.steps = steps
        if isinstance(record, FileAnalyzerRecord):
            self.data_quality = record.data_quality
        if isinstance(record, ReporterRecord) and record.result is not None:
            self.report = record.result.text
        if self.status != "running":
            return False
        if record.status == "failed":
            self.status = "failed"
        elif isinstance(record, ReporterRecord):
            self.status = "completed"
        return self.status != "running"

    @property
    def total_duration_ms(self) -> float | None:
        finished_at = self.steps.last_finished_at()
        if self.status == "running" or finished_at is None:
            return None
        return round((finished_at - self.requested_at).total_seconds() * 1000, 2)

    def to_document(self) -> dict:
        """JSON-safe document served by the API. Derived values are computed here."""
        analysis = self.steps.of_kind("file_analyzer")
        mixer = self.steps.of_kind("mixer")
        return {
            "id": str(self.id), "prompt": self.prompt,
            "requested_at": self.requested_at.isoformat(), "status": self.status,
            "steps": {"items": [item.model_dump(mode="json") for item in self.steps]},
            "data_quality": self.data_quality, "report": self.report,
            "file_analyses": analysis.file_analyses if isinstance(analysis, FileAnalyzerRecord) else [],
            "evidence": analysis.evidence if isinstance(analysis, FileAnalyzerRecord) else [],
            "synthesis": mixer.result if isinstance(mixer, MixerRecord) else None,
            "missing_information": self.steps.missing_information(),
            "agent_errors": [error.model_dump(mode="json") for error in self.steps.errors()],
            "total_duration_ms": self.total_duration_ms,
        }

    @classmethod
    def restore(cls, document: dict) -> "Report":
        """Rebuild the aggregate from a stored document, ignoring the derived values."""
        return cls.model_validate({key: document[key] for key in
                                   ("id", "prompt", "requested_at", "status", "steps",
                                    "data_quality", "report")})
