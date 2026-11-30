"""LLM adapter for reviewing outputs at workflow checkpoints."""

from __future__ import annotations

import json
from dataclasses import asdict

from iqana.modules.dataset.infrastructure.metrics.metric_catalog import DEFAULT_WINDOWS, metrics_for_context
from iqana.shared.infrastructure.agent_json import ask_json
from iqana.shared.application.ports import AgentGateway
from iqana.modules.dataset.domain.errors import AgentOutputError
from iqana.modules.dataset.domain.market import (
    DataAnalysis,
    InsightReport,
    MarketContext,
    MetricMatrix,
    ResearchPlan,
    ReviewRequest,
    ReviewResult,
)
from iqana.shared.application.ports import EventBus, WorkflowEvent

CRITIC_SYSTEM = """\
You are a generic quality critic for an agent workflow.
Review the supplied stage output against its objective, input and checks.
Do not redo the task and do not invent facts. Identify concrete objections,
risks, and required changes. Accept the result only if it is sufficiently
grounded and coherent for the stated checks. Some stages may state that
deterministic code has already validated their output; in that case, do not
reject merely because the raw source data is not repeated in the review input.
Review the declared validation contract and the output's uncertainty instead.
Check that the stage has extracted the useful implications of its evidence,
compared relevant alternatives or horizons, and made material contradictions
or coverage limits visible. Flag generic or repetitive claims when they replace
a specific evidence-based conclusion. Do not demand extra length or reject a
concise output that already answers the objective clearly.

Reply with JSON only:
{
  "accepted": true,
  "objections": [],
  "risks": [],
  "required_changes": []
}
"""


class LLMCriticAdapter:
    def __init__(self, llm: AgentGateway, attempts: int = 2, event_bus: EventBus | None = None) -> None:
        self._llm = llm
        self._attempts = attempts
        self._event_bus = event_bus

    def run(self, request: ReviewRequest) -> ReviewResult:
        return ask_json(
            self._llm,
            CRITIC_SYSTEM,
            json.dumps(asdict(request), ensure_ascii=False, default=str),
            lambda data: self._parse(request.stage, data),
            self._attempts,
        )

    def review_context(self, run_id: str, context: MarketContext, attempt: int = 1) -> ReviewResult:
        return self._review(run_id, ReviewRequest(
            stage="contexter",
            objective="Identify what the selected dataset represents and define the conclusions/questions that the rest of the workflow should investigate.",
            input_data={"dataset_profile": context.input_profile, "source": "validated daily candles", "validation_contract": [
                "the loader validates the CSV shape and timestamps",
                "pattern outputs use schema validation",
                "observations are grounded in pattern reports",
            ]},
            output_data={"context": asdict(context)},
            checks=("dataset description matches the supplied profile", "analysis goal respects the series semantics and explicit scope limitations", "trade_signal_applicable agrees with the objective and loaded evidence", "unsupported requested objectives are declared uncovered rather than replaced with adjacent conclusions", "research questions are answerable and useful to downstream stages", "risk scope matches the supplied series and level/rationale are evidence-grounded", "regime is valid", "observations are evidence-grounded and useful", "available pattern fragments are compared", "gaps and caveats are explicit"),
        ), attempt)

    def review_plan(self, run_id: str, context: MarketContext, plan: ResearchPlan, attempt: int = 1) -> ReviewResult:
        return self._review(run_id, ReviewRequest(
            stage="planner",
            objective="Select useful metrics and windows for the supplied context.",
            input_data={
                "context": asdict(context),
                # The effective registry is series-specific: price/volume use
                # the built-in catalog, while on-chain metrics come from the
                # profiled document. Show the critic the same allow-list that
                # the planner's parser enforces, so an empty document-level
                # registry is not mistaken for an empty price catalog.
                "allowed_registry": {
                    "metrics": list(metrics_for_context(context)),
                    "windows": list(DEFAULT_WINDOWS),
                    "asset": context.asset,
                },
                "validation_contract": "Planner output has already been checked against allowed_registry; only flag a registry violation if a selected item is absent from that explicit allow-list.",
            },
            output_data={"plan": asdict(plan)},
            checks=("every selected metric and window is in allowed_registry", "questions test distinct context-derived hypotheses", "where possible, windows or metric dimensions provide useful comparisons", "unsupported items are declared"),
        ), attempt)

    def review_analysis(self, run_id: str, context: MarketContext, plan: ResearchPlan, metrics: MetricMatrix, analysis: DataAnalysis, attempt: int = 1) -> ReviewResult:
        return self._review(run_id, ReviewRequest(
            stage="data_analyst",
            objective="Interpret deterministic metrics and produce the objective-specific conclusion.",
            input_data={
                "context": asdict(context),
                "plan": asdict(plan),
                "metrics": asdict(metrics),
                "available_drilldown_metrics": [
                    metric for metric in metrics_for_context(context)
                    if metric not in plan.metrics
                ],
                "drilldown_registry_note": "This list is the complete allowed set for one drill-down; requested metrics outside it are unavailable.",
            },
            output_data={"analysis": asdict(analysis)},
            checks=("analysis follows the contexter's objective and scope limitations", "next-candle direction and trading signal are present only when explicitly required by the objective, not for historical trend/reversal research", "historical direction claims are supported by metrics covering those periods or explicitly qualified as context descriptions that the selected metrics do not verify", "when the objective is a historical reversal, the summary clearly accounts for the supplied dated high, decline/low and recovery", "dated context observations retain their exact chronology and are not combined into an unsupported sequence", "when trade_signal_applicable is true, the output includes a cautious uncalibrated price bias and research signal; otherwise trading fields are null and summary states the objective-specific conclusion", "each supplied metric has a concise interpretation that answers its plan question", "supporting and opposing evidence are considered", "requested drill-down metrics are in the explicit available_drilldown_metrics list", "confidence_basis explains the evidence-strength score without presenting it as a probability"),
        ), attempt)

    def review_insights(self, run_id: str, context: MarketContext, metrics: MetricMatrix, analysis: DataAnalysis, insights: InsightReport, attempt: int = 1) -> ReviewResult:
        return self._review(run_id, ReviewRequest(
            stage="insight_generator",
            objective="Synthesize the analysis without adding unsupported facts.",
            input_data={"context": asdict(context), "metrics": asdict(metrics), "analysis": asdict(analysis)},
            output_data={"insights": asdict(insights)},
            checks=("claims are grounded in available metrics or dated context observations", "cover central objective and material temporal comparisons explicitly supplied by context, including recovery versus prior peak and whether a stated range persisted when applicable", "for decline/recovery pace and scale, compare the dated endpoints, approximate move size and elapsed time wherever the context supplies them", "for a dated activity/volume sequence, quantify material endpoint moves and elapsed days; identify volume data as sampled readings, not daily totals", "do not infer typical low/high activity from statistics lacking a reference period/as-of date or undocumented ratio conventions", "endpoint multiples and percentage changes are arithmetically correct", "do not mark a supplied endpoint unavailable or label an answerable comparison unresolved", "do not label a question unresolved when dated context observations answer it", "distinct insights connect evidence to implications", "insights preserve the contexter's objective and scope limitations", "insights do not create or alter an inapplicable trading signal", "risks and contradictions are visible"),
        ), attempt)

    def _review(self, run_id: str, request: ReviewRequest, attempt: int) -> ReviewResult:
        from time import perf_counter

        started_at = perf_counter()
        self._publish(run_id, "critic_started", stage=request.stage, attempt=attempt)
        result = self.run(request)
        self._publish(
            run_id,
            "critic_review",
            stage=result.stage,
            attempt=attempt,
            accepted=result.accepted,
            duration_seconds=round(perf_counter() - started_at, 3),
            objections=list(result.objections),
            risks=list(result.risks),
            required_changes=list(result.required_changes),
        )
        return result

    def _publish(self, run_id: str, name: str, **data: object) -> None:
        if self._event_bus:
            self._event_bus.publish(WorkflowEvent(run_id, name, data))

    @staticmethod
    def _parse(stage: str, data: dict) -> ReviewResult:
        accepted = data.get("accepted")
        if not isinstance(accepted, bool):
            raise AgentOutputError("accepted must be a boolean")

        def strings(name: str) -> tuple[str, ...]:
            value = data.get(name, [])
            if not isinstance(value, list) or not all(isinstance(item, str) for item in value):
                raise AgentOutputError(f"{name} must be a list of strings")
            return tuple(value)

        return ReviewResult(
            stage=stage,
            accepted=accepted,
            objections=strings("objections"),
            risks=strings("risks"),
            required_changes=strings("required_changes"),
        )
