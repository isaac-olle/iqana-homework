"""LLM adapter for the insight-generation use case port."""

from __future__ import annotations

import json

from iqana.shared.infrastructure.agent_json import ask_json
from iqana.shared.application.ports import AgentGateway
from iqana.modules.dataset.domain.errors import AgentOutputError
from iqana.modules.dataset.domain.market import (
    DataAnalysis,
    Evidence,
    Insight,
    InsightReport,
    MarketContext,
    MetricMatrix,
    ResearchPlan,
    ReviewResult,
)

INSIGHT_GENERATOR_SYSTEM = """\
You are the insight generator in a market-data research workflow.
Synthesize the supplied context, deterministic metric values, and data analyst
conclusion into useful objective-specific findings. Do not calculate metrics,
invent values, or change the analyst's conclusion. Every insight evidence item
must reference an available metric exactly as supplied. Dated observations and
price levels supplied in context are also valid evidence for timeline and
market-structure conclusions; preserve their stated dates and values. You may
derive approximate absolute change, percentage change, multiples and elapsed
time from explicitly supplied dated numeric endpoints when needed to answer a
comparison. Show these as endpoint calculations, and never fill in a missing
value or date.
Keep the synthesis aligned with the contexter's report_objective,
dataset_understanding, analysis_goal, and research_questions. Do not infer price
direction from non-price evidence alone. If context.trade_signal_applicable is
true, synthesize the applicable directional research evidence carefully. If it
is false, do not discuss a next-candle prediction or trading signal; qualify the
objective-specific conclusion instead. Preserve
context.market_risk.scope and its uncertainty; do not extend an activity or
dataset-behavior assessment into price risk.
Carry forward any explicit objective-coverage gap from the contexter; do not
present findings on an adjacent data type as an answer to that objective.

Cover the central objective and all material temporal comparisons in the
supplied context before adding secondary cross-metric findings. In particular,
when context describes a recovery after a decline, compare that recovery with
the prior major peak if both values are supplied; when it asks whether a range
persisted, compare the later observations with that range and state whether it
continued or broke. Do not call a question unresolved when supplied dated
observations answer it. These context-based comparisons may cite the dated
context observations in their statements; the insight evidence array remains
reserved for exact metric-matrix references.
For questions about decline/recovery pace and scale, identify the supplied
start, extreme and recovery endpoints for each episode, then compare direction,
absolute and percentage move, and elapsed calendar time when those endpoints
are present. Use the actual dated observations and levels in context. If an
endpoint is present, do not call it unavailable or repeat that claim in a
follow-up. If one episode lacks a comparable endpoint, state precisely which
endpoint is missing and still compare the dimensions supported by the other
available endpoints.
For a dated activity or volume sequence, account for every material supplied
surge and its later sample: report endpoint values, approximate multiples or
percentage changes, and elapsed calendar days wherever both values are given.
When a follow-up date is given without its value, report only the elapsed time;
do not invent the move size. For quote_volume, consistently call these sampled
readings, not daily totals, and include material long-term shifts in the stated
objective (for example early-to-late period scale changes) alongside the
latest sequence.

Interpret metrics conservatively when their basis is incomplete. Do not call a
median or other statistic "low" or "high relative to normal" without a stated
reference period and as-of date. If an SMA ratio's numerator, denominator or
sign convention is undocumented, report its numeric sign/value only and say
that the convention limits interpretation; do not infer low activity from a
negative ratio. Correct endpoint arithmetic carefully: final/start gives the
multiple, (final-start)/start gives percentage change, and elapsed days come
from the supplied dates.

Your responsibility is synthesis, not repetition. Do not restate the analyst's
summary, the context summary, or a metric value without explaining a new
relationship. Prefer 3-5 distinct findings when evidence supports them, such
as agreement or conflict across horizons, trend-vs-volatility tension,
regime-vs-signal tension, concentrated evidence, or a condition that would
invalidate the interpretation. Compare at least two distinct pieces of
evidence for a cross-metric claim; if the dataset cannot support that, state
the limitation instead of manufacturing a relationship. Each insight must
answer "so what?" and use distinct evidence where possible. signal_explanation must
explain how the findings qualify the existing objective-specific conclusion in
at most two sentences; it must not issue a new conclusion. Put only unresolved contradictions in
contradictions, only decision-relevant limitations in risks, and only concrete
next checks in conditions_to_reconsider/follow_up_questions.

Reply with JSON only:
{
  "headline": "...",
  "insights": [{
    "title": "...",
    "statement": "...",
    "evidence": [{"metric": "return_7d", "asset": "BTCUSDT", "window": "7d", "value": 0.0}]
  }],
  "signal_explanation": "...",
  "contradictions": ["..."],
  "risks": ["..."],
  "conditions_to_reconsider": ["..."],
  "follow_up_questions": ["..."]
}
"""


class LLMInsightGeneratorAdapter:
    def __init__(self, llm: AgentGateway, attempts: int = 2) -> None:
        self._llm = llm
        self._attempts = attempts

    def run(
        self,
        context: MarketContext,
        plan: ResearchPlan,
        metrics: MetricMatrix,
        analysis: DataAnalysis,
        feedback: ReviewResult | None = None,
    ) -> InsightReport:
        payload = {
            "context": {
                "regime": context.current_regime,
                "asset": context.asset,
                "series_type": context.series_type,
                "summary": context.summary,
                "observations": [item.__dict__ for item in context.observations],
                "key_levels": [item.__dict__ for item in context.key_levels],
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
            "plan": {"questions": list(plan.questions), "metrics": list(plan.metrics)},
            "metrics": [item.__dict__ for item in metrics.values],
            "data_analysis": {
                "next_candle_prediction": analysis.next_candle_prediction,
                "buy": analysis.buy,
                "signal": analysis.signal,
                "confidence": analysis.confidence,
                "confidence_basis": analysis.confidence_basis,
                "metric_interpretations": list(analysis.metric_interpretations),
                "summary": analysis.summary,
                "evidence": [item.__dict__ for item in analysis.evidence],
                "risks": list(analysis.risks),
                "conditions": list(analysis.conditions),
                "missing_evidence": list(analysis.missing_evidence),
                "requested_metrics": list(analysis.requested_metrics),
            },
        }
        if feedback:
            payload["critic_feedback"] = {
                "objections": list(feedback.objections),
                "required_changes": list(feedback.required_changes),
            }
        return ask_json(
            self._llm,
            INSIGHT_GENERATOR_SYSTEM,
            json.dumps(payload, ensure_ascii=False),
            lambda data: self._parse(data, metrics),
            self._attempts,
        )

    @staticmethod
    def _parse(data: dict, metrics: MetricMatrix) -> InsightReport:
        def string(name: str) -> str:
            value = data.get(name, "")
            if not isinstance(value, str):
                raise AgentOutputError(f"{name} must be a string")
            return value

        def strings(name: str) -> tuple[str, ...]:
            value = data.get(name, [])
            if not isinstance(value, list) or not all(isinstance(item, str) for item in value):
                raise AgentOutputError(f"{name} must be a list of strings")
            return tuple(value)

        available = {
            (item.metric, item.asset, item.window): item.value
            for item in metrics.values
            if item.available and item.value is not None
        }

        def parse_evidence(raw_items: object) -> tuple[Evidence, ...]:
            if not isinstance(raw_items, list):
                raise AgentOutputError("evidence must be a list")
            result: list[Evidence] = []
            for raw in raw_items:
                if not isinstance(raw, dict):
                    raise AgentOutputError("each evidence item must be an object")
                key = (raw.get("metric"), raw.get("asset"), raw.get("window"))
                value = raw.get("value")
                if key not in available:
                    raise AgentOutputError(f"evidence is not available: {key}")
                if isinstance(value, bool) or not isinstance(value, (int, float)):
                    raise AgentOutputError("evidence value must be numeric")
                if abs(float(value) - available[key]) > 1e-9:
                    raise AgentOutputError(f"evidence value does not match matrix: {key}")
                result.append(Evidence(key[0], key[1], key[2], float(value)))
            return tuple(result)

        raw_insights = data.get("insights", [])
        if not isinstance(raw_insights, list):
            raise AgentOutputError("insights must be a list")
        insights: list[Insight] = []
        for raw in raw_insights:
            if not isinstance(raw, dict):
                raise AgentOutputError("each insight must be an object")
            title, statement = raw.get("title"), raw.get("statement")
            if not isinstance(title, str) or not isinstance(statement, str):
                raise AgentOutputError("insight title and statement must be strings")
            insights.append(Insight(title, statement, parse_evidence(raw.get("evidence", []))))
        return InsightReport(
            headline=string("headline"),
            insights=tuple(insights),
            signal_explanation=string("signal_explanation"),
            contradictions=strings("contradictions"),
            risks=strings("risks"),
            conditions_to_reconsider=strings("conditions_to_reconsider"),
            follow_up_questions=strings("follow_up_questions"),
        )
