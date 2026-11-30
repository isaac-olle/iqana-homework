"""What the report knows about each step that ran for it.

Every record carries the common interface (identity, status, timing, errors, gaps). The
payload each kind adds is kept as the step published it; only what the report derives
something from is typed.
"""
from datetime import datetime
from typing import Annotated, Literal, Union

from pydantic import BaseModel, ConfigDict, Field, TypeAdapter, model_validator


class StepError(BaseModel):
    event: str
    stage: str
    agent: str | None = None
    call_kind: str | None = None
    attempt: int | None = None
    error_type: str | None = None
    message: str
    timestamp: datetime | None = None


class StepRecord(BaseModel):
    model_config = ConfigDict(frozen=True, extra="allow")

    step_id: str
    kind: str
    status: Literal["completed", "failed"]
    started_at: datetime
    finished_at: datetime
    error: str | None = None
    missing_information: list[str] = Field(default_factory=list)
    agent_errors: list[StepError] = Field(default_factory=list)

    @model_validator(mode="before")
    @classmethod
    def record_failure_as_error(cls, data):
        """A failed step reports its own failure as one more error, once."""
        if not isinstance(data, dict) or data.get("status") != "failed":
            return data
        errors = list(data.get("agent_errors") or [])
        if not any(item.get("event") == "workflow_failed" for item in errors if isinstance(item, dict)):
            errors.append({"event": "workflow_failed", "stage": data["kind"],
                           "message": (data.get("error") or "")[:2000],
                           "timestamp": data["finished_at"]})
        return {**data, "agent_errors": errors}


class ContexterRecord(StepRecord):
    kind: Literal["contexter"] = "contexter"
    result: dict | None = None


class FileAnalyzerRecord(StepRecord):
    kind: Literal["file_analyzer"] = "file_analyzer"
    file_analyses: list[dict] = Field(default_factory=list)
    evidence: list[dict] = Field(default_factory=list)
    data_quality: list[dict] = Field(default_factory=list)


class MixerRecord(StepRecord):
    kind: Literal["mixer"] = "mixer"
    result: dict | None = None


class ReportText(BaseModel):
    text: str


class ReporterRecord(StepRecord):
    kind: Literal["reporter"] = "reporter"
    result: ReportText | None = None


StepRecordValue = Annotated[
    Union[ContexterRecord, FileAnalyzerRecord, MixerRecord, ReporterRecord],
    Field(discriminator="kind"),
]

_PARSER = TypeAdapter(StepRecordValue)


def parse_step_record(primitives: dict) -> StepRecordValue:
    return _PARSER.validate_python(primitives)
