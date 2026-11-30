"""Analysis aggregate and its domain events."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime, timezone
from typing import Any

from iqana.modules.dataset.domain.dataset import Dataset
from iqana.modules.dataset.domain.market import (
    DataAnalysis,
    FinalReport,
    InsightReport,
    MarketContext,
    MetricMatrix,
    ResearchPlan,
    ReviewResult,
)


@dataclass(frozen=True)
class AnalysisEvent:
    analysis_id: str
    name: str
    step: str
    data: dict[str, Any] = field(default_factory=dict)
    occurred_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())


class Analysis:
    """Aggregate root for the progressive multi-agent analysis workflow."""

    def __init__(
        self,
        run_id: str,
        dataset: Dataset,
        *,
        start_date: date | None = None,
        end_date: date | None = None,
        criticism: bool = True,
    ) -> None:
        self.run_id = run_id
        self.dataset = dataset
        self.start_date = start_date
        self.end_date = end_date
        self.criticism = criticism
        self.status = "started"
        self.context: MarketContext | None = None
        self.plan: ResearchPlan | None = None
        self.metrics: MetricMatrix | None = None
        self.data_analysis: DataAnalysis | None = None
        self.insights: InsightReport | None = None
        self.final_report: FinalReport | None = None
        self.critic_reviews: list[ReviewResult] = []
        self._events: list[AnalysisEvent] = [
            AnalysisEvent(
                run_id,
                "analysis_started",
                "analysis",
                {
                    "file": str(dataset.path),
                    "start_date": start_date.isoformat() if start_date else None,
                    "end_date": end_date.isoformat() if end_date else None,
                    "criticism": criticism,
                },
            )
        ]

    def set_context(self, context: MarketContext) -> None:
        self.context = context
        self._record("context_set", "contexter", {"regime": context.current_regime})

    def set_plan(self, plan: ResearchPlan) -> None:
        self._require(self.context is not None, "context must be set before plan")
        self.plan = plan
        self._record("plan_set", "planner", {"metrics": list(plan.metrics), "windows": list(plan.windows)})

    def set_metrics(self, metrics: MetricMatrix) -> None:
        self._require(self.plan is not None, "plan must be set before metrics")
        self.metrics = metrics
        self._record("metrics_set", "metric_calculator", {"count": len(metrics.values)})

    def set_data_analysis(self, analysis: DataAnalysis) -> None:
        self._require(self.metrics is not None, "metrics must be set before data analysis")
        self.data_analysis = analysis
        self._record("data_analysis_set", "data_analyst", {"prediction": analysis.next_candle_prediction})

    def set_insights(self, insights: InsightReport) -> None:
        self._require(self.data_analysis is not None, "data analysis must be set before insights")
        self.insights = insights
        self._record("insights_set", "insight_generator", {"headline": insights.headline})

    def add_critic_review(self, review: ReviewResult) -> None:
        self.critic_reviews.append(review)
        self._record("critic_review_set", review.stage, {"accepted": review.accepted})

    def set_final_report(self, report: FinalReport) -> None:
        self._require(self.insights is not None, "insights must be set before final report")
        self.final_report = report
        self._record("final_report_set", "reporter", {})

    def finish(self, duration_seconds: float) -> None:
        self.status = "completed"
        self._record("analysis_finished", "analysis", {"duration_seconds": duration_seconds})

    def fail(self, error: str) -> None:
        self.status = "failed"
        self._record("analysis_failed", "analysis", {"error": error})

    def pull_events(self) -> tuple[AnalysisEvent, ...]:
        events = tuple(self._events)
        self._events.clear()
        return events

    def _record(self, name: str, step: str, data: dict[str, Any]) -> None:
        self._events.append(AnalysisEvent(self.run_id, name, step, data))

    @staticmethod
    def _require(condition: bool, message: str) -> None:
        if not condition:
            raise ValueError(message)
