"""Use case: analyze a data file.

Top-level orchestrator: validates the input and delegates the workflow stages.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import date, datetime, timezone
from time import perf_counter
from pathlib import Path
from typing import TypeVar

from iqana.modules.dataset.application.analyze.contexter import Contexter
from iqana.modules.dataset.application.analyze.ports import (
    DataAnalyst,
    Critic,
    FileChecker,
    MetricCalculator,
    Planner,
    RunLogger,
    InsightGenerator,
    ReportWriter,
    Reporter,
)
from iqana.modules.dataset.domain.dataset import Dataset
from iqana.modules.dataset.domain.analisis import Analysis
from iqana.modules.dataset.domain.errors import DatasetNotFoundError
from iqana.modules.dataset.domain.errors import AgentOutputError
from iqana.modules.dataset.domain.market import (
    DataAnalysis,
    InsightReport,
    FinalReport,
    ReviewResult,
    MarketContext,
    MetricMatrix,
    ResearchPlan,
)
from iqana.shared.application.ports import EventBus
from iqana.modules.dataset.application.analyze.reviewed_step_runner import StepRunner, WorkflowEventSink


@dataclass(frozen=True)
class AnalyzeInput:
    file: Path
    asset: str | None = "BTCUSDT"
    series_type: str = "price"
    start_date: date | None = None
    end_date: date | None = None
    criticism: bool = True
    dataset_description: str | None = None
    timestamp_column: str = "Timestamp"
    timestamp_format: str | None = "%Y-%m-%d %H:%M:%S"
    analysis_columns: tuple[str, ...] = ()
    context_anchor_column: str | None = None


@dataclass(frozen=True)
class AnalyzeOutput:
    run_id: str
    dataset: Dataset
    context: MarketContext
    plan: ResearchPlan | None = None
    metrics: MetricMatrix | None = None
    analysis: DataAnalysis | None = None
    insights: InsightReport | None = None
    report: FinalReport | None = None
    critic_reviews: tuple[ReviewResult, ...] = ()
    duration_seconds: float = 0.0


def new_run_id() -> str:
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    return f"{stamp}-{uuid.uuid4().hex[:6]}"


T = TypeVar("T")


class Analyze:
    def __init__(
        self,
        files: FileChecker,
        contexter: Contexter,
        planner: Planner | None = None,
        metric_calculator: MetricCalculator | None = None,
        logger: RunLogger | None = None,
        data_analyst: DataAnalyst | None = None,
        insight_generator: InsightGenerator | None = None,
        reporter: Reporter | None = None,
        report_writer: ReportWriter | None = None,
        critic: Critic | None = None,
        event_bus: EventBus | None = None,
        max_critic_retries: int = 2,
    ) -> None:
        self._files = files
        self._contexter = contexter
        self._planner = planner
        self._metric_calculator = metric_calculator
        self._logger = logger
        self._data_analyst = data_analyst
        self._insight_generator = insight_generator
        self._reporter = reporter
        self._report_writer = report_writer
        self._critic = critic
        self._event_bus = event_bus
        self._max_critic_retries = max_critic_retries
        self._event_sink = WorkflowEventSink(event_bus, logger)

    def execute(self, data: AnalyzeInput, *, run_id: str | None = None) -> AnalyzeOutput:
        run_id = run_id or new_run_id()
        started_at = perf_counter()
        self._event_sink.emit(run_id, "run_started", file=str(data.file))
        if not self._files.exists(data.file):
            self._event_sink.emit(run_id, "input_invalid", reason="file_not_found")
            raise DatasetNotFoundError(f"input file does not exist: {data.file}")
        dataset = Dataset(
            path=data.file,
            asset=data.asset,
            series_type=data.series_type,
            description=data.dataset_description,
            timestamp_column=data.timestamp_column,
            timestamp_format=data.timestamp_format,
            analysis_columns=data.analysis_columns,
            context_anchor_column=data.context_anchor_column,
            start_date=data.start_date,
            end_date=data.end_date,
        )
        aggregate = Analysis(
            run_id,
            dataset,
            start_date=data.start_date,
            end_date=data.end_date,
            criticism=data.criticism,
        )
        self._publish_analysis_events(aggregate)

        reviews: list[ReviewResult] = []
        steps = StepRunner(
            run_id,
            WorkflowEventSink(self._event_bus, self._logger),
            critic=self._critic if data.criticism else None,
            max_retries=self._max_critic_retries,
        )
        context = steps.run(
            "contexter",
            lambda feedback: self._contexter.build(dataset, feedback=feedback),
            lambda value, attempt: self._critic.review_context(run_id, value, attempt),  # type: ignore[union-attr]
            on_review=lambda result: self._record_review(result, reviews, aggregate),
        )
        aggregate.set_context(context)
        self._publish_analysis_events(aggregate)
        self._event_sink.emit(
            run_id,
            "context_created",
            regime=context.current_regime,
            dataset_understanding=context.dataset_understanding,
            report_objective=context.report_objective,
            analysis_goal=context.analysis_goal,
            market_risk=context.market_risk.__dict__ if context.market_risk else None,
            trade_signal_applicable=context.trade_signal_applicable,
            research_questions=list(context.research_questions),
            gaps=list(context.gaps),
        )
        plan = (
            steps.run(
                "planner",
                lambda feedback: self._planner.run(context, feedback=feedback),  # type: ignore[union-attr]
                lambda value, attempt: self._critic.review_plan(run_id, context, value, attempt),  # type: ignore[union-attr]
                on_review=lambda result: self._record_review(result, reviews, aggregate),
            )
            if self._planner
            else None
        )
        if plan:
            aggregate.set_plan(plan)
            self._publish_analysis_events(aggregate)
            self._event_sink.emit(
                run_id,
                "planner_output",
                questions=list(plan.questions),
                assets=list(plan.assets),
                metrics=list(plan.metrics),
                windows=list(plan.windows),
                justification=plan.justification,
                not_covered=list(plan.not_covered),
            )
        metrics = (
            steps.run(
                "metric_calculator",
                lambda _feedback: self._metric_calculator.calculate(dataset, plan),  # type: ignore[union-attr]
            )
            if self._metric_calculator and plan
            else None
        )
        if metrics:
            aggregate.set_metrics(metrics)
            self._publish_analysis_events(aggregate)
            self._event_sink.emit(
                run_id,
                "metrics_calculated",
                values=[
                    {
                        "metric": value.metric,
                        "asset": value.asset,
                        "window": value.window,
                        "value": value.value,
                        "available": value.available,
                        "reason": value.reason,
                        "as_of": value.as_of,
                        "observations": value.observations,
                    }
                    for value in metrics.values
                ],
                warnings=list(metrics.warnings),
            )
        analysis = (
            steps.run(
                "data_analyst",
                lambda feedback: self._data_analyst.run(context, plan, metrics, feedback=feedback),  # type: ignore[union-attr]
                lambda value, attempt: self._critic.review_analysis(run_id, context, plan, metrics, value, attempt),  # type: ignore[union-attr]
                on_review=lambda result: self._record_review(result, reviews, aggregate),
            )
            if self._data_analyst and plan and metrics
            else None
        )
        if analysis:
            aggregate.set_data_analysis(analysis)
            self._publish_analysis_events(aggregate)
            self._event_sink.emit(
                run_id,
                "data_analysis",
                next_candle_prediction=analysis.next_candle_prediction,
                buy=analysis.buy,
                signal=analysis.signal,
                trade_signal_applicable=context.trade_signal_applicable,
                confidence=analysis.confidence,
                summary=analysis.summary,
                evidence=[evidence.__dict__ for evidence in analysis.evidence],
                risks=list(analysis.risks),
                conditions=list(analysis.conditions),
                missing_evidence=list(analysis.missing_evidence),
                requested_metrics=list(analysis.requested_metrics),
            )
        if (
            analysis
            and analysis.requested_metrics
            and self._planner
            and self._metric_calculator
            and plan
        ):
            # One bounded drill-down: analyst -> planner -> deterministic
            # metrics -> analyst. This cannot become an unbounded agent loop.
            requested = analysis.requested_metrics
            self._event_sink.emit(
                run_id,
                "analysis_drilldown_requested",
                missing_evidence=list(analysis.missing_evidence),
                requested_metrics=list(requested),
            )
            plan = steps.run(
                "planner",
                lambda feedback: self._planner.run(context, feedback=feedback, drilldown=requested),  # type: ignore[union-attr]
                lambda value, attempt: self._critic.review_plan(run_id, context, value, attempt),  # type: ignore[union-attr]
                on_review=lambda result: self._record_review(result, reviews, aggregate),
            )
            aggregate.set_plan(plan)
            self._publish_analysis_events(aggregate)
            metrics = steps.run(
                "metric_calculator",
                lambda _feedback: self._metric_calculator.calculate(dataset, plan),  # type: ignore[union-attr]
            )
            aggregate.set_metrics(metrics)
            self._publish_analysis_events(aggregate)
            analysis = steps.run(
                "data_analyst",
                lambda feedback: self._data_analyst.run(context, plan, metrics, feedback=feedback),  # type: ignore[union-attr]
                lambda value, attempt: self._critic.review_analysis(run_id, context, plan, metrics, value, attempt),  # type: ignore[union-attr]
                on_review=lambda result: self._record_review(result, reviews, aggregate),
            )
            aggregate.set_data_analysis(analysis)
            self._publish_analysis_events(aggregate)
        insights = (
            steps.run(
                "insight_generator",
                lambda feedback: self._insight_generator.run(context, plan, metrics, analysis, feedback=feedback),  # type: ignore[union-attr]
                lambda value, attempt: self._critic.review_insights(run_id, context, metrics, analysis, value, attempt),  # type: ignore[union-attr]
                on_review=lambda result: self._record_review(result, reviews, aggregate),
            )
            if self._insight_generator and plan and metrics and analysis
            else None
        )
        if insights:
            aggregate.set_insights(insights)
            self._publish_analysis_events(aggregate)
            self._event_sink.emit(
                run_id,
                "insight_generation",
                headline=insights.headline,
                insights=[
                    {
                        "title": item.title,
                        "statement": item.statement,
                        "evidence": [evidence.__dict__ for evidence in item.evidence],
                    }
                    for item in insights.insights
                ],
                signal_explanation=insights.signal_explanation,
                contradictions=list(insights.contradictions),
                risks=list(insights.risks),
                conditions_to_reconsider=list(insights.conditions_to_reconsider),
                follow_up_questions=list(insights.follow_up_questions),
            )
        report = (
            steps.run(
                "reporter",
                lambda _feedback: self._reporter.run(context, plan, metrics, analysis, insights),  # type: ignore[union-attr]
            )
            if self._reporter and plan and metrics and analysis and insights
            else None
        )
        if report:
            aggregate.set_final_report(report)
            self._publish_analysis_events(aggregate)
            if self._report_writer:
                self._report_writer.write(run_id, report, metrics)
            self._event_sink.emit(run_id, "report_generated", executive_summary=report.executive_summary)

        duration_seconds = round(perf_counter() - started_at, 3)
        aggregate.finish(duration_seconds)
        self._publish_analysis_events(aggregate)
        self._event_sink.emit(run_id, "run_finished", duration_seconds=duration_seconds)

        return AnalyzeOutput(
            run_id=run_id,
            dataset=dataset,
            context=context,
            plan=plan,
            metrics=metrics,
            analysis=analysis,
            insights=insights,
            report=report,
            critic_reviews=tuple(reviews),
            duration_seconds=duration_seconds,
        )

    # Compatibility facade for callers from the first orchestration version.
    # New code should use StepRunner directly through execute().
    def _run_reviewed(self, run_id, stage, produce, review, reviews, aggregate=None):
        sink = WorkflowEventSink(self._event_bus, self._logger)
        runner = StepRunner(run_id, sink, critic=self._critic, max_retries=self._max_critic_retries)
        return runner.run(stage, produce, review, on_review=reviews.append)

    def _publish_analysis_events(self, aggregate: Analysis) -> None:
        for event in aggregate.pull_events():
            payload = {"analysis_id": event.analysis_id, "step": event.step, **event.data}
            self._event_sink.emit(event.analysis_id, event.name, **payload)


    @staticmethod
    def _record_review(
        result: ReviewResult,
        reviews: list[ReviewResult],
        aggregate: Analysis,
    ) -> None:
        reviews.append(result)
        aggregate.add_critic_review(result)

