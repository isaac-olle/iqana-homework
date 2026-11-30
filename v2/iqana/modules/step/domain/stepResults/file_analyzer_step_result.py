from datetime import datetime, timezone
from typing import Literal

from pydantic import Field

from iqana.shared.ports.sources import Context, DataQualityIssue
from ..file_analysis_result import FileAnalysis
from ..information_gaps import consolidate_information_gaps
from ..step_result import StepResult


class FileAnalyzerStepResult(StepResult):
    """Outcome of analyzing every file selected by the Contexter, concurrently."""

    kind: Literal["file_analyzer"] = "file_analyzer"
    context: Context | None = None
    file_analyses: list[FileAnalysis] = Field(default_factory=list)
    evidence: list[dict] = Field(default_factory=list)
    data_quality: list[DataQualityIssue] = Field(default_factory=list)
    missing_information: list[str] = Field(default_factory=list)
    dictionary: str = ""

    @classmethod
    def new_succeeded(cls, *, prompt: str, context: Context, file_analyses: list[FileAnalysis],
                      gaps: list[str], data_quality: list[DataQualityIssue],
                      dictionary: str, started_at: datetime, duration_ms: float) -> "FileAnalyzerStepResult":
        return cls(status="completed", input={"prompt": prompt}, context=context,
                   file_analyses=file_analyses, evidence=_deduplicate(file_analyses),
                   data_quality=data_quality, dictionary=dictionary,
                   missing_information=consolidate_information_gaps(gaps),
                   started_at=started_at, finished_at=datetime.now(timezone.utc),
                   duration_ms=duration_ms, cost_usd=None,
                   critic_steps=[step for analysis in file_analyses
                                 for file_step in analysis.steps for step in file_step.critic_steps])

    @classmethod
    def new_failed(cls, *, prompt: str, error: str, started_at: datetime,
                   duration_ms: float) -> "FileAnalyzerStepResult":
        return cls(status="failed", input={"prompt": prompt}, error=error,
                   started_at=started_at, finished_at=datetime.now(timezone.utc),
                   duration_ms=duration_ms, cost_usd=None)


def _deduplicate(file_analyses: list[FileAnalysis]) -> list[dict]:
    """Keep one row when several files request the same calculation."""
    unique: dict[tuple, dict] = {}
    for analysis in file_analyses:
        for row in analysis.evidence:
            key = (row.get("file"), row.get("column"), row.get("operation"), row.get("window"))
            unique.setdefault(key, row)
    return list(unique.values())
