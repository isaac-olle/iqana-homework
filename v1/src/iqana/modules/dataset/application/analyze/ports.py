"""Ports: what the use case needs from the outside."""

from __future__ import annotations

from pathlib import Path
from typing import Protocol, Sequence

from iqana.modules.dataset.domain.candle import Candle
from iqana.modules.dataset.domain.dataset import Dataset
from iqana.modules.dataset.domain.market import (
    DataAnalysis,
    InsightReport,
    FinalReport,
    ReviewRequest,
    ReviewResult,
    MarketContext,
    MetricMatrix,
    ResearchPlan,
    PatternReport,
)


class FileChecker(Protocol):
    def exists(self, path: Path) -> bool:
        """Tell whether the file exists."""
        ...


class CandleLoader(Protocol):
    def load(self, path: Path) -> list[Candle]:
        """Read the file and return the daily candles."""
        ...


class DatasetProfiler(Protocol):
    def profile(self, dataset: Dataset) -> dict[str, object]:
        """Describe available numeric columns, units and data coverage."""
        ...


class PatternAnalyzer(Protocol):
    def run(
        self,
        candles: Sequence[Candle],
        *,
        series_type: str = "price",
        dataset_profile: dict[str, object] | None = None,
    ) -> PatternReport:
        ...


class ContextSynthesizer(Protocol):
    def run(
        self,
        reports: Sequence[PatternReport],
        last_close: Candle,
        gaps: Sequence[str],
        feedback: ReviewResult | None = None,
        dataset_profile: dict[str, object] | None = None,
    ) -> MarketContext:
        ...


class Planner(Protocol):
    """Application port for selecting the next research metrics."""

    def run(self, context: MarketContext, feedback: ReviewResult | None = None, *, drilldown: Sequence[str] = ()) -> ResearchPlan:
        """Create a bounded research plan from the contexter output."""
        ...


class MetricCalculator(Protocol):
    """Port for deterministic calculation of the planner's selected metrics."""

    def calculate(self, dataset: Dataset, plan: ResearchPlan) -> MetricMatrix:
        """Calculate the requested metrics without calling an LLM."""
        ...


class RunLogger(Protocol):
    """Port for recording structured, per-run workflow events."""

    def log(self, run_id: str, event: str, **data: object) -> None:
        ...


class DataAnalyst(Protocol):
    """Port for interpreting a validated metric matrix."""

    def run(
        self,
        context: MarketContext,
        plan: ResearchPlan,
        metrics: MetricMatrix,
        feedback: ReviewResult | None = None,
    ) -> DataAnalysis:
        ...


class InsightGenerator(Protocol):
    """Port for synthesizing grounded analysis into report-ready insights."""

    def run(
        self,
        context: MarketContext,
        plan: ResearchPlan,
        metrics: MetricMatrix,
        analysis: DataAnalysis,
        feedback: ReviewResult | None = None,
    ) -> InsightReport:
        ...


class Reporter(Protocol):
    """Port for producing a report from the complete run state."""

    def run(
        self,
        context: MarketContext,
        plan: ResearchPlan,
        metrics: MetricMatrix,
        analysis: DataAnalysis,
        insights: InsightReport,
    ) -> FinalReport:
        ...


class ReportWriter(Protocol):
    """Port for persisting report artifacts for a run."""

    def write(self, run_id: str, report: FinalReport, metrics: MetricMatrix | None = None) -> None:
        ...


class Critic(Protocol):
    """Generic review port shared by all LLM-agent checkpoints."""

    def run(self, request: ReviewRequest) -> ReviewResult:
        ...

    def review_context(self, run_id: str, context: MarketContext, attempt: int = 1) -> ReviewResult:
        ...

    def review_plan(self, run_id: str, context: MarketContext, plan: ResearchPlan, attempt: int = 1) -> ReviewResult:
        ...

    def review_analysis(self, run_id: str, context: MarketContext, plan: ResearchPlan, metrics: MetricMatrix, analysis: DataAnalysis, attempt: int = 1) -> ReviewResult:
        ...

    def review_insights(self, run_id: str, context: MarketContext, metrics: MetricMatrix, analysis: DataAnalysis, insights: InsightReport, attempt: int = 1) -> ReviewResult:
        ...
