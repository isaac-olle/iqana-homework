"""LLM adapter for producing a report from validated run state."""

from __future__ import annotations

import json

from iqana.shared.infrastructure.agent_json import ask_json
from iqana.shared.application.ports import AgentGateway
from iqana.modules.dataset.domain.errors import AgentOutputError
from iqana.modules.dataset.domain.market import (
    DataAnalysis,
    FinalReport,
    InsightReport,
    MarketContext,
    MetricMatrix,
    ResearchPlan,
)

REPORTER_SYSTEM = """\
You are the reporter for a market-data research workflow.
Write a concise final report from the supplied run state and contexter objective. You are an editor,
not another analyst: do not calculate metrics, invent facts, add evidence, or
change the data analyst prediction or buy/sell/hold/unknown signal. Use the insight
generator's findings as the analysis layer. This is a research signal, never
an executed order.

Each output field has one job and must not repeat another field:
- executive_summary: the objective-specific conclusion, the strongest supporting or opposing evidence,
  and its practical implication in 2-3 sentences.
- context: use the contexter's report_objective, dataset_understanding, and analysis_goal to explain
  what this run analyzes and which conclusions it can support, then state regime,
  qualitative market risk with its scope, date coverage, and gaps; no metric interpretation.
  If the requested objective is not supported by the loaded columns, say so
  plainly and do not frame adjacent evidence as answering it.
- metrics_summary: compact factual inventory of selected metric values/availability,
  followed by one short reason for each selected metric from plan.justification.
- prediction_and_signal: when context.trade_signal_applicable is true, the analyst's uncalibrated directional bias and research signal, its evidence-strength basis, and one caveat. Otherwise return null; lead with the actual objective-specific conclusion and omit trading language.
- analysis: prioritize the most useful cross-metric insights. For each, connect
  the evidence, explain why the relationship matters, and include material
  counter-evidence or uncertainty. Do not restate context or list raw metrics.
- risks_and_limitations: deduplicated material limitations only.
- follow_up: concrete checks or data needed next, not generic disclaimers.

Prefer omission over repetition. Do not copy the same sentence into multiple
sections, and keep the whole report materially shorter than the combined
source payload.

Reply with JSON only:
{
  "executive_summary": "...",
  "context": "...",
  "metrics_summary": "...",
  "prediction_and_signal": "... or null when not applicable",
  "analysis": "...",
  "risks_and_limitations": ["..."],
  "follow_up": ["..."]
}
"""


class LLMReporterAdapter:
    def __init__(self, llm: AgentGateway, attempts: int = 2) -> None:
        self._llm = llm
        self._attempts = attempts

    def run(
        self,
        context: MarketContext,
        plan: ResearchPlan,
        metrics: MetricMatrix,
        analysis: DataAnalysis,
        insights: InsightReport,
    ) -> FinalReport:
        payload = {
            "context": {
                "regime": context.current_regime,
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
            "plan": {
                "questions": list(plan.questions),
                "metrics": list(plan.metrics),
                "windows": list(plan.windows),
                "justification": plan.justification,
                "not_covered": list(plan.not_covered),
            },
            "metrics": [item.__dict__ for item in metrics.values],
            "data_analysis": analysis.__dict__,
            "insights": {
                "headline": insights.headline,
                "insights": [item.__dict__ for item in insights.insights],
                "signal_explanation": insights.signal_explanation,
                "risks": list(insights.risks),
                "contradictions": list(insights.contradictions),
                "conditions_to_reconsider": list(insights.conditions_to_reconsider),
                "follow_up_questions": list(insights.follow_up_questions),
            },
        }
        return ask_json(
            self._llm,
            REPORTER_SYSTEM,
            json.dumps(payload, ensure_ascii=False, default=str),
            lambda data: self._parse(data, trade_signal_applicable=context.trade_signal_applicable),
            self._attempts,
        )

    @staticmethod
    def _parse(data: dict, *, trade_signal_applicable: bool = True) -> FinalReport:
        def text(name: str) -> str:
            value = data.get(name, "")
            if not isinstance(value, str):
                raise AgentOutputError(f"{name} must be a string")
            return value

        def optional_text(name: str) -> str | None:
            value = data.get(name)
            if value is None:
                return None
            if not isinstance(value, str):
                raise AgentOutputError(f"{name} must be a string or null")
            return value

        def strings(name: str) -> tuple[str, ...]:
            value = data.get(name, [])
            if not isinstance(value, list) or not all(isinstance(item, str) for item in value):
                raise AgentOutputError(f"{name} must be a list of strings")
            return tuple(value)

        prediction_and_signal = optional_text("prediction_and_signal")
        if trade_signal_applicable and prediction_and_signal is None:
            raise AgentOutputError("prediction_and_signal is required for a directional price objective")
        if not trade_signal_applicable and prediction_and_signal is not None:
            raise AgentOutputError("prediction_and_signal must be null when inapplicable to the objective")
        return FinalReport(
            executive_summary=text("executive_summary"),
            context=text("context"),
            metrics_summary=text("metrics_summary"),
            prediction_and_signal=prediction_and_signal,
            analysis=text("analysis"),
            risks_and_limitations=strings("risks_and_limitations"),
            follow_up=strings("follow_up"),
        )
