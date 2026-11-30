"""Contracts implemented by step infrastructure adapters."""
from __future__ import annotations
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date
from typing import Protocol
from uuid import UUID

from iqana.shared.ports.sources import Catalog, Context, Selection, Source
from iqana.modules.step.domain.evidence import EvidenceRequest, Measurement
from iqana.modules.step.domain.file_analysis_inputs import EvidenceAnswer, ScannedStudy
from iqana.modules.step.domain.inputs import ReportBrief, ReportEvidence
from .evidence import AnalysisTurn
from .step import Step, StepKind
from .stepResults.contexter_step_result import ContexterStepResult
from .stepResults.file_analyzer_step_result import FileAnalyzerStepResult
from .stepResults.insighter_step_result import InsighterStepResult
from .stepResults.mixer_step_result import MixerStepResult
from .stepResults.reporter_step_result import ReporterStepResult
from .stepResults.swapper_step_result import SwapperStepResult


class StepRepository(Protocol):
    def save(self, step: Step) -> None: ...
    def get(self, report_id: UUID, kind: StepKind) -> Step | None: ...


class StepPublisher(Protocol):
    async def publish(self, step: Step) -> None:
        """Announce that `step` has finished so the rest of the workflow can react."""
        ...


class Contexter(Protocol):
    async def contextualize(self, prompt: str, run_id: str) -> ContexterStepResult: ...


class FileAnalyzer(Protocol):
    async def analyze(self, prompt: str, context: Context, run_id: str) -> FileAnalyzerStepResult: ...


class Mixer(Protocol):
    async def mix(self, evidence: ReportEvidence, run_id: str) -> MixerStepResult: ...


class Reporter(Protocol):
    async def report(self, brief: ReportBrief, run_id: str) -> ReporterStepResult: ...


@dataclass(frozen=True)
class ReportAgents:
    contexter: Contexter
    mixer: Mixer
    reporter: Reporter


class Job(Protocol):
    """A unit of work that a JobRunner can execute concurrently with others."""
    async def run(self) -> object: ...


class JobRunner(Protocol):
    async def run(self, jobs: Sequence[Job]) -> list[object | BaseException]:
        """Run every job concurrently, returning each result or exception in job order."""
        ...


class FileInsighter(Protocol):
    async def insight(self, study: ScannedStudy, run_id: str) -> InsighterStepResult: ...


@dataclass(frozen=True)
class FileAnalysisAgents:
    insighter: FileInsighter
    data_analyzer: object


class FileSwapper(Protocol):
    async def swap(self, source: Source, selection: Selection, start: date,
                   end: date) -> SwapperStepResult: ...


class MetricCalculator(Protocol):
    async def measure(self, source: Source, requests: list[Measurement],
                      start: date, end: date) -> list[dict]: ...


class EvidenceAsker(Protocol):
    async def ask(self, catalog: Catalog, requests: list[EvidenceRequest],
                  start: date, end: date) -> EvidenceAnswer: ...


class FileAnalysisValidator(Protocol):
    def validate_analysis(self, turn: AnalysisTurn, catalog: Catalog, context: Context,
                          evidence: list[dict]) -> str: ...
