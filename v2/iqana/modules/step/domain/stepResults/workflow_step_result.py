from typing import Literal

from pydantic import Field

from ..step_result import StepResult
from .agent_error import AgentError


class WorkflowStepResult(StepResult):
    kind: Literal["workflow"] = "workflow"
    agent_errors: list[AgentError] = Field(default_factory=list)
