from typing import Literal
from pydantic import Field

from iqana.shared.ports.agent_results import AnalyticalFinding
from ..step_result import StepResult


class DataAnalyzerStepResult(StepResult):
    kind: Literal["data_analyzer"] = "data_analyzer"
    findings: list[AnalyticalFinding]
    evidence: list[dict]
    missing_information: list[str] = Field(default_factory=list)
