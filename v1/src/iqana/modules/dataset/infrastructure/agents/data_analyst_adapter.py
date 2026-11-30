"""LLM adapter for interpreting deterministic metrics."""

from __future__ import annotations

import json

from iqana.modules.dataset.infrastructure.metrics.metric_catalog import metrics_for_context
from iqana.shared.infrastructure.agent_json import ask_json
from iqana.shared.application.ports import AgentGateway
from iqana.modules.dataset.domain.errors import AgentOutputError
from iqana.modules.dataset.domain.market import (
    DataAnalysis,
    Evidence,
    MarketContext,
    MetricMatrix,
    ResearchPlan,
    ReviewResult,
)

PREDICTIONS = ("up", "down", "sideways", "unknown")
SIGNALS = ("buy", "sell", "hold", "unknown")

DATA_ANALYST_SYSTEM = """\
You are the data analyst in a market-data research workflow.
Interpret only the deterministic metric values supplied to you. Do not
calculate metrics, invent values, or make claims unsupported by evidence.
Inspect the full evidence set before forming the conclusion. Compare short and longer
windows where meaningful, separate distinct evidence dimensions, and identify
which independent metrics agree or conflict. Explain the strongest supporting
and opposing evidence. Do not treat correlated metrics as independent
confirmation.
Read context.trade_signal_applicable. If true, estimate an uncalibrated
directional bias for the next candle and a buy/sell/hold research signal. If
false, return null for next_candle_prediction, signal, and buy; instead make
the summary the primary conclusion for context.analysis_goal, including a
qualitative risk assessment when that is the objective. Never force a trading
signal into a non-trading objective. Do not turn missing evidence into hold or
sell. A signal, when present, is not an order.
Only cite evidence entries whose values are available in the input.
Keep the evidence sources distinct: the metric matrix supports quantitative
claims for its listed windows; context observations support only the specific
dated events and values they explicitly state. Do not turn a context narrative
into a continuous historical trend, or claim that a multi-year rise/decline is
established when the corresponding period-specific metrics are absent. In
that case, say that the supplied context describes the episode but the selected
metrics do not verify its direction or magnitude.
Preserve chronology when summarizing dated observations. Check the dates and
sequence before combining events into a pattern; do not describe separate
revisits in different months as one uninterrupted sequence, and do not imply
that a later event preceded an earlier decline. If the order or relationship
is ambiguous, report the observations separately with their dates.
Use context.observations and context.key_levels to answer historical questions
that the selected metric windows cannot cover. For a historical reversal
objective, clearly describe the dated sequence of major high, subsequent low
or decline, and recovery when those observations are supplied. Do not replace
that account with a shorter metric such as a 90-day drawdown, and do not state
a next-candle direction when the objective is historical.
Use context.report_objective, analysis_goal, and research_questions as the run's objective.
Use context.market_risk as qualitative framing for matching metrics; do not
claim that selected metrics establish a broader risk scope than stated.
If context.caveats or dataset_understanding says the selected input cannot
answer the requested objective, state that scope gap; do not substitute a
different conclusion just because other metrics exist.
Use the objective and research questions to decide what the metrics mean. Do
not assume every report requires a next-candle prediction or trading signal.

This dataset has no predictive backtest or calibration. If the objective asks
for a next-candle direction, state it only as an uncalibrated directional
bias, never as an established prediction. Give confidence as an uncalibrated
evidence-strength score using the supplied evidence: start at 0.50, adjust for
independent support, contradictions, unavailable key metrics and coverage, and
clamp to [0, 1]. Explain the factors in confidence_basis. Do not describe this
score as a probability or calibrated confidence.

If the matrix does not contain enough evidence, list the missing evidence and
request only additional metrics that are explicitly listed in
available_drilldown_metrics. The planner may run one bounded drill-down.
If the objective is not directional price research, do not request price
direction as a side effect. Interpret every supplied available
metric briefly in metric_interpretations, including what its value means for
the plan's question. Set confidence_basis to a concise explanation of the
evidence-strength factors used for the numeric score. Describe a trading signal
as a research signal only when one applies.
When a signal is not applicable, you may still request registered metrics that
would resolve a stated evidence gap for the actual objective.

Your responsibility ends at the metric-grounded conclusion. Do not write a
market overview, repeat the context narrative, or produce report prose. The
summary must state the primary conclusion for context.analysis_goal in 1-3
sentences, including the key dated reversal when that is central to the goal.
Risks must be specific to the conclusion or metric limitations; conditions must say what new
evidence would change it. Do not duplicate the same sentence in summary, risks,
and conditions.

Reply with JSON only:
{
  "next_candle_prediction": "up|down|sideways|unknown|null",
  "signal": "buy|sell|hold|unknown|null",
  "buy": true|null,
  "confidence": 0.0,
  "confidence_basis": "...",
  "summary": "...",
  "metric_interpretations": ["metric_name: interpretation"],
  "evidence": [{"metric": "return_7d", "asset": "BTCUSDT", "window": "7d", "value": 0.0}],
  "risks": ["..."],
  "conditions": ["..."],
  "missing_evidence": ["..."],
  "requested_metrics": ["return_1d"]
}
"""


class LLMDataAnalystAdapter:
    def __init__(self, llm: AgentGateway, attempts: int = 2) -> None:
        self._llm = llm
        self._attempts = attempts

    def run(self, context: MarketContext, plan: ResearchPlan, metrics: MetricMatrix, feedback: ReviewResult | None = None) -> DataAnalysis:
        payload = {
            "context": {
                "regime": context.current_regime,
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
            "plan": {
                "questions": list(plan.questions),
                "metrics": list(plan.metrics),
                "windows": list(plan.windows),
            },
            "metrics": [
                {
                    "metric": item.metric,
                    "asset": item.asset,
                    "window": item.window,
                    "value": item.value,
                    "available": item.available,
                    "reason": item.reason,
                    "as_of": item.as_of,
                    "observations": item.observations,
                }
                for item in metrics.values
            ],
            "warnings": list(metrics.warnings),
            "available_drilldown_metrics": [
                metric for metric in metrics_for_context(context)
                if metric not in plan.metrics
            ],
        }
        if feedback:
            payload["critic_feedback"] = {
                "objections": list(feedback.objections),
                "required_changes": list(feedback.required_changes),
            }
        return ask_json(
            self._llm,
            DATA_ANALYST_SYSTEM,
            json.dumps(payload, ensure_ascii=False),
            lambda data: self._parse(
                data,
                metrics,
                allowed_requests=set(payload["available_drilldown_metrics"]),
                trade_signal_applicable=context.trade_signal_applicable,
            ),
            self._attempts,
        )

    @staticmethod
    def _parse(
        data: dict,
        metrics: MetricMatrix,
        *,
        allowed_requests: set[str] | None = None,
        trade_signal_applicable: bool = True,
    ) -> DataAnalysis:
        prediction = data.get("next_candle_prediction")
        signal = data.get("signal")
        buy = data.get("buy")
        if trade_signal_applicable:
            if prediction not in PREDICTIONS:
                raise AgentOutputError(f"invalid next_candle_prediction: {prediction!r}")
            if signal is None:
                if not isinstance(buy, bool):
                    raise AgentOutputError("signal or boolean buy must be provided for a trading objective")
                signal = "buy" if buy else "hold"
            if signal not in SIGNALS:
                raise AgentOutputError(f"invalid signal: {signal!r}")
            if buy is not None and not isinstance(buy, bool):
                raise AgentOutputError("buy must be a boolean or null")
            buy = signal == "buy"
        elif any(value is not None for value in (prediction, signal, buy)):
            raise AgentOutputError("trading fields must be null when the contexter says they do not apply")
        confidence = data.get("confidence")
        if isinstance(confidence, bool) or not isinstance(confidence, (int, float)):
            raise AgentOutputError("confidence must be numeric")
        if not 0 <= confidence <= 1:
            raise AgentOutputError("confidence must be between 0 and 1")

        def strings(name: str) -> tuple[str, ...]:
            value = data.get(name, [])
            if not isinstance(value, list) or not all(isinstance(item, str) for item in value):
                raise AgentOutputError(f"{name} must be a list of strings")
            return tuple(value)

        raw_evidence = data.get("evidence", [])
        if not isinstance(raw_evidence, list):
            raise AgentOutputError("evidence must be a list")
        available = {
            (item.metric, item.asset, item.window): item.value
            for item in metrics.values
            if item.available and item.value is not None
        }
        evidence: list[Evidence] = []
        for raw in raw_evidence:
            if not isinstance(raw, dict):
                raise AgentOutputError("each evidence item must be an object")
            key = (raw.get("metric"), raw.get("asset"), raw.get("window"))
            value = raw.get("value")
            if key not in available:
                raise AgentOutputError(f"evidence does not reference an available metric: {key}")
            if isinstance(value, bool) or not isinstance(value, (int, float)):
                raise AgentOutputError("evidence value must be numeric")
            if abs(float(value) - available[key]) > 1e-9:
                raise AgentOutputError(f"evidence value does not match metric matrix: {key}")
            evidence.append(Evidence(key[0], key[1], key[2], float(value)))

        summary = data.get("summary", "")
        if not isinstance(summary, str):
            raise AgentOutputError("summary must be a string")
        missing_evidence = strings("missing_evidence")
        requested_metrics = strings("requested_metrics")
        invalid_requests = set(requested_metrics) - (allowed_requests or set())
        if invalid_requests:
            raise AgentOutputError(
                f"requested_metrics are not available for bounded drill-down: {sorted(invalid_requests)}"
            )
        confidence_basis = data.get("confidence_basis", "")
        if not isinstance(confidence_basis, str):
            raise AgentOutputError("confidence_basis must be a string")
        if not confidence_basis.strip():
            raise AgentOutputError("confidence_basis must explain the evidence-strength score")
        interpretations = strings("metric_interpretations")
        if len(interpretations) < len(available):
            raise AgentOutputError("metric_interpretations must briefly interpret every available metric")
        return DataAnalysis(
            next_candle_prediction=prediction,
            buy=buy,
            confidence=float(confidence),
            summary=summary,
            evidence=tuple(evidence),
            risks=strings("risks"),
            conditions=strings("conditions"),
            signal=signal,
            missing_evidence=missing_evidence,
            requested_metrics=requested_metrics,
            confidence_basis=confidence_basis,
            metric_interpretations=interpretations,
        )
