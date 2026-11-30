"""Events published when a workflow step finishes.

Each carries the step's JSON-safe primitives, so subscribers (the next step, the report
projection) never need to read another module's storage.
"""
from typing import Literal
from uuid import UUID

from pydantic import BaseModel

from .event import Event


class StepPayload(BaseModel):
    report_id: UUID
    step_id: UUID
    step: dict


class ContexterCompleted(Event, StepPayload):
    event_type: Literal["contexter_completed"] = "contexter_completed"


class FileAnalysisCompleted(Event, StepPayload):
    event_type: Literal["file_analysis_completed"] = "file_analysis_completed"


class MixerCompleted(Event, StepPayload):
    event_type: Literal["mixer_completed"] = "mixer_completed"


class ReporterCompleted(Event, StepPayload):
    event_type: Literal["reporter_completed"] = "reporter_completed"


class StepFailed(Event, StepPayload):
    event_type: Literal["step_failed"] = "step_failed"
