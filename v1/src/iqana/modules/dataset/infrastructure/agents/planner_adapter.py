"""LLM adapter for selecting research questions and metric windows.

The planner chooses research questions from a bounded registry. It does not
calculate metrics; that remains deterministic application code.
"""

from __future__ import annotations

import json
from typing import Sequence

from iqana.modules.dataset.infrastructure.metrics.metric_catalog import DEFAULT_WINDOWS, metrics_for_context
from iqana.shared.infrastructure.agent_json import ask_json
from iqana.shared.application.ports import AgentGateway
from iqana.modules.dataset.domain.errors import AgentOutputError
from iqana.modules.dataset.domain.market import MarketContext, ResearchPlan, ReviewResult

PLANNER_SYSTEM = """\
You are the research planner for a market-data analysis workflow.
Choose a small, useful set of questions, metrics and time windows from the
provided registry. Never invent a metric or asset. Do not calculate values and
do not make trading recommendations. Put unsupported questions in not_covered.
Treat the contexter's report_objective, dataset_understanding, analysis_goal,
and research_questions
as the brief for this run. Translate its questions into measurable metric/window
checks; preserve the distinction between price direction and descriptive
analysis of volume or other non-price series. If the input cannot answer one of
the contexter's questions, say so in not_covered rather than forcing a price
signal from unrelated data.
Turn the context's strongest observations into a balanced investigation: where
the registry allows it, compare short and longer horizons and cover distinct
dimensions such as direction, volatility, drawdown/range, or volume activity.
Prefer 3–6 precise, non-duplicate questions over a list of loosely related
metrics. Each question should test a clear hypothesis or resolve an uncertainty
from the context. Select only the metrics needed to answer them; do not pad the
plan. State what comparison each selected metric contributes in its
justification.

Use market_context.market_risk as the qualitative risk framing from the
contexter. Select metrics that can investigate that specific risk scope; do not
reinterpret activity or dataset-behavior risk as price risk.
For multivariate on-chain data, use registry metric_definitions to choose
distinct evidence across documented categories only. A metric named
column::latest is the latest value; ::mean_30d is the 30-day mean; ::change_30d
is the absolute change from the first to last available value in that window.
Compare a latest value with its 30-day mean/change when useful. Never select
columns marked unclassified. Do not infer price direction from on-chain evidence
alone; follow the contexter's objective and scope when deciding what the
selected evidence can support.

Coverage is a hard constraint. The market_context.gaps entries are unavailable
date intervals, not merely low-confidence observations. Do not ask for a
"past N days" metric ending at the last close when that lookback intersects a
gap. Do not describe such a metric as current or answerable. If the latest
interval is unavailable, explicitly say so in not_covered and in the relevant
justification, while still selecting useful registry metrics/windows for an
older, fully observed episode described by the context. Phrase those questions
as historical/available-period questions so they cannot be mistaken for a
current reading. An empty plan is not acceptable when the context describes an
observed historical episode and the registry contains compatible metrics.

The selected metrics must be justified individually, selected windows must be
listed explicitly, and every question must be answerable by the selected
metric/window pair. If no asset is identified by market_context, do not invent
one: use an asset-agnostic question and leave assets empty.

Reply with JSON only:
{
  "questions": ["..."],
  "assets": ["BTCUSDT"],
  "metrics": ["return_7d"],
  "windows": ["7d"],
  "justification": {"metric_name": "why it matters"},
  "not_covered": ["..."]
}
"""

class LLMPlannerAdapter:
    def __init__(self, llm: AgentGateway, attempts: int = 2) -> None:
        self._llm = llm
        self._attempts = attempts

    def run(
        self,
        context: MarketContext,
        feedback: ReviewResult | None = None,
        *,
        assets: Sequence[str] = ("BTCUSDT",),
        metrics: Sequence[str] | None = None,
        windows: Sequence[str] = DEFAULT_WINDOWS,
        drilldown: Sequence[str] = (),
    ) -> ResearchPlan:
        available_metrics = tuple(metrics) if metrics is not None else metrics_for_context(context)
        # Dataset identity is authoritative when the contexter supplied it.
        # The fallback is retained for the small standalone planner API and its
        # existing callers, where the registry is the only asset declaration.
        allowed_assets = (context.asset,) if context.asset is not None else tuple(assets)
        payload = {
            "market_context": {
                "asset": context.asset,
                "series_type": context.series_type,
                "current_regime": context.current_regime,
                "observations": [observation.__dict__ for observation in context.observations],
                "summary": context.summary,
                "caveats": context.caveats,
                "dataset_understanding": context.dataset_understanding,
                "analysis_goal": context.analysis_goal,
                "research_questions": list(context.research_questions),
                "report_objective": context.report_objective,
                "market_risk": context.market_risk.__dict__ if context.market_risk else None,
                "trade_signal_applicable": context.trade_signal_applicable,
                "gaps": list(context.gaps),
                "document_profile": context.input_profile.get("document_profile", {}),
            },
            "registry": {
                "assets": list(allowed_assets),
                "metrics": list(available_metrics),
                "metric_definitions": (
                    context.input_profile.get("document_profile", {}).get("metric_registry", [])
                    if context.series_type == "on_chain" and isinstance(context.input_profile.get("document_profile"), dict)
                    else []
                ),
                "windows": list(windows),
            },
            "coverage_policy": {
                "gaps_are_unavailable": True,
                "latest_gap_warning": (
                    "Do not treat lookbacks ending at the last close as current "
                    "if they overlap the latest unavailable interval."
                    if context.gaps else None
                ),
            },
            "analyst_drilldown": {
                "requested_metrics": list(drilldown),
                "instruction": "Consider these requests, but select them only if they are useful and in the registry.",
            },
        }
        if feedback:
            payload["critic_feedback"] = {
                "objections": list(feedback.objections),
                "required_changes": list(feedback.required_changes),
            }
        return ask_json(
            self._llm,
            PLANNER_SYSTEM,
            json.dumps(payload, ensure_ascii=False),
            lambda data: self._parse(
                data,
                allowed_assets,
                available_metrics,
                windows,
                require_nonempty=bool(context.observations or context.summary.strip()),
            ),
            self._attempts,
        )

    @staticmethod
    def _parse(
        data: dict,
        assets: Sequence[str],
        metrics: Sequence[str],
        windows: Sequence[str],
        *,
        require_nonempty: bool = True,
    ) -> ResearchPlan:
        def strings(name: str) -> tuple[str, ...]:
            value = data.get(name, [])
            if not isinstance(value, list) or not all(isinstance(item, str) for item in value):
                raise AgentOutputError(f"{name} must be a list of strings")
            return tuple(value)

        questions = strings("questions")
        selected_assets = strings("assets")
        selected_metrics = strings("metrics")
        selected_windows = strings("windows")
        not_covered = strings("not_covered")
        justification = data.get("justification", {})
        if not isinstance(justification, dict) or not all(
            isinstance(key, str) and isinstance(value, str)
            for key, value in justification.items()
        ):
            raise AgentOutputError("justification must be an object of strings")

        allowed = {
            "assets": set(assets),
            "metrics": set(metrics),
            "windows": set(windows),
        }
        for name, values in (
            ("assets", selected_assets),
            ("metrics", selected_metrics),
            ("windows", selected_windows),
        ):
            unknown = set(values) - allowed[name]
            if unknown:
                raise AgentOutputError(f"planner selected unknown {name}: {sorted(unknown)}")
        unknown_justifications = set(justification) - set(selected_metrics)
        if unknown_justifications:
            raise AgentOutputError(
                f"justification contains unselected metrics: {sorted(unknown_justifications)}"
            )
        if require_nonempty and (not selected_metrics or not selected_windows or not questions):
            raise AgentOutputError(
                "planner must select at least one investigable question, metric, and window "
                "when the context contains an observed episode"
            )
        missing_justifications = set(selected_metrics) - set(justification)
        if missing_justifications:
            raise AgentOutputError(
                f"missing justification for selected metrics: {sorted(missing_justifications)}"
            )
        return ResearchPlan(
            questions=questions,
            assets=selected_assets,
            metrics=selected_metrics,
            windows=selected_windows,
            justification=dict(justification),
            not_covered=not_covered,
        )
