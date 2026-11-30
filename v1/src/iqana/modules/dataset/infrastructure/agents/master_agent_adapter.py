"""LLM adapter for synthesizing the dataset context and research brief."""

from __future__ import annotations

import json
from datetime import date
from dataclasses import asdict
from typing import Sequence

from iqana.shared.infrastructure.agent_json import ask_json
from iqana.shared.application.ports import AgentGateway
from iqana.modules.dataset.domain.candle import Candle
from iqana.modules.dataset.domain.errors import AgentOutputError
from iqana.modules.dataset.domain.market import (
    CONFIDENCES,
    TRENDS,
    MarketContext,
    PatternReport,
    PatternObservation,
    Level,
    ReviewResult,
    MarketRiskAssessment,
)

MASTER_SYSTEM = """\
You are the dataset contexter. You will receive an authoritative profile of
the input file/series, pattern reports of every fragment (each with its
period), the last known value, and the list of fragments that could not be
analyzed. First explain what this dataset actually represents using the profile;
do not infer fields that were not loaded into the analysis.

Build a deeper but concise global reading and research brief. Do not compute
indicators, make predictions, or give buy/sell recommendations. The downstream
planner depends on this context, so surface specific, evidence-backed quick
insights that can become research questions rather than generic market prose.
Inspect dataset_profile.document_profile to understand which columns and
documented metrics exist, their coverage, and their units. Derive the objective
and questions from this per-file profile and the supplied series semantics.
Questions must be answerable from loaded data; exclude unclassified or poorly
covered fields rather than guessing their meaning.
Define the analysis goal and 3–6 concrete questions that the rest of the
workflow should answer. Follow dataset_profile.objective_guidance: a price series
may support a cautious directional research stance; quote volume and other
non-price series should focus on what they measure (for example activity,
instability, spikes or contraction) and must not be treated as buy/sell evidence
by themselves. Make clear what conclusions this file can and cannot support.
Also assess risk for the series actually supplied. Return a bounded qualitative
assessment with scope price, activity, on_chain, or dataset_behavior; level low, moderate,
high, or unknown; confidence low, medium, or high; and a short rationale tied
to observed evidence and coverage. For a price series, assess price volatility
and instability. For quote volume, assess activity instability; volume alone
does not establish price direction. For on-chain inputs, assess on-chain
conditions from those metrics. Do not infer price direction from non-price
evidence alone. Unknown is appropriate when evidence is thin or
conflicting. This is a market-condition assessment, not a forecast.
Decide whether a buy/sell/hold research signal and next-candle direction are
part of this run's objective. Return trade_signal_applicable=true only when the
objective explicitly asks for a forward-looking next-candle estimate and a
directional research signal, and the loaded data supports price-direction
analysis. A historical price-trend, reversal, drawdown or recovery objective
does not ask for a next-candle forecast: return false for those objectives.
Otherwise return false; downstream trading fields are omitted and agents
present the objective-specific historical or descriptive conclusion.
For multivariate/on-chain inputs, inspect document_profile.columns and the
document_profile.metric_registry. Choose the analysis goal and questions from
documented, sufficiently covered fields. Keep valuation, profitability, holder
behavior, network activity, sentiment and derivatives distinct; do not claim
categories that are absent or poorly covered. Pattern reports may describe
only the selected context anchor, not the entire document.

Do this:
- Merge support and resistance levels that appear in several fragments at very
  close prices: they are a single level, and the more fragments repeat it, the
  stronger it is.
- Describe the current regime. Prioritize a small set of useful insights:
  whether direction persisted or changed, whether moves accelerated or slowed,
  whether ranges or levels recurred, and which turning points matter most.
  Compare earlier and later fragments when possible, and distinguish broad
  structure from the latest analyzed behavior. Mention conflicting evidence.
  Only draw comparisons supported by the supplied observations and dates.
- When choosing key levels, prioritize the support and resistance closest to
  the last price.
- Fragments overlap by a few days: do not count the same event twice.
- State explicitly what you could not see (missing fragments, low confidence).
- If the unavailable interval reaches the last known close, set
  current_regime to "unknown". A regime from the latest analyzed fragment is
  not the current regime when the intervening period is unavailable.
- Keep dates consistent: do not claim a report covers dates inside an
  unavailable interval, and distinguish the known candle close from pattern
  coverage.

Rules:
- You may only cite levels present in the reports. Never invent any.
- If the reports contradict each other, say so instead of picking one.

Reply with JSON only:
{
  "dataset_understanding": "What the selected file/series represents and its coverage",
  "analysis_goal": "The main type of conclusion this run should produce",
  "trade_signal_applicable": false,
  "market_risk": {"scope": "price|activity|on_chain|dataset_behavior", "level": "low|moderate|high|unknown",
                  "rationale": "Evidence and limitations", "confidence": "low|medium|high"},
  "research_questions": ["Specific, answerable question grounded in this input"],
  "current_regime": "up|down|sideways|unknown",
  "key_levels": [{"type": "support|resistance", "price": 0,
                  "confidence": "low|medium|high", "seen_in_chunks": 1}],
  "observations": [{"kind": "", "statement": "", "value": null,
                     "evidence_dates": ["YYYY-MM-DD"],
                     "confidence": "low|medium|high"}],
  "summary": "A concise overall reading, prioritizing the current state and the most important change",
  "caveats": ""
}
"""

# A master level must match (± this margin) one from some report.
LEVEL_TOLERANCE = 0.02


class LLMMasterAgentAdapter:
    def __init__(self, llm: AgentGateway, attempts: int = 2) -> None:
        self._llm = llm
        self._attempts = attempts

    def run(
        self,
        reports: Sequence[PatternReport],
        last_close: Candle,
        gaps: Sequence[str],
        feedback: ReviewResult | None = None,
        dataset_profile: dict[str, object] | None = None,
    ) -> MarketContext:
        payload = {
            "dataset_profile": dataset_profile or {},
            "last_close": {"date": last_close.day, "close": last_close.close},
            "reports": [asdict(r) for r in reports],
            "unavailable_chunks": list(gaps),
        }
        if feedback:
            payload["critic_feedback"] = {
                "objections": list(feedback.objections),
                "required_changes": list(feedback.required_changes),
            }
        prompt = json.dumps(payload, ensure_ascii=False, default=str)
        return ask_json(
            self._llm,
            MASTER_SYSTEM,
            prompt,
            lambda data: parse_context(
                data,
                reports,
                gaps,
                last_close.day,
                expected_risk_scope=(dataset_profile or {}).get("market_risk_scope"),
                force_unknown_regime=(dataset_profile or {}).get("series_type") == "on_chain",
            ),
            self._attempts,
        )


def parse_context(
    data: dict,
    reports: Sequence[PatternReport],
    gaps: Sequence[str],
    last_close_day=None,
    expected_risk_scope: object = None,
    force_unknown_regime: bool = False,
) -> MarketContext:
    regime = data.get("current_regime")
    if regime not in TRENDS:
        raise AgentOutputError(f"invalid current_regime: {regime!r}")
    if force_unknown_regime:
        regime = "unknown"
    if last_close_day:
        for gap in gaps:
            start_text, end_text = gap.split(" to ", 1)
            if date.fromisoformat(start_text) <= last_close_day <= date.fromisoformat(end_text):
                regime = "unknown"
                break

    raw_levels = data.get("key_levels", [])
    levels: list[Level] = []
    available_levels = [level for report in reports for level in report.levels]
    for raw in raw_levels:
        if not isinstance(raw, dict) or raw.get("type") not in {"support", "resistance"}:
            raise AgentOutputError("each key level must be a support or resistance object")
        price = raw.get("price")
        if isinstance(price, bool) or not isinstance(price, (int, float)):
            raise AgentOutputError("key level price must be numeric")
        matches = [level for level in available_levels if level.type == raw["type"] and abs(level.price - price) / max(abs(level.price), 1) <= LEVEL_TOLERANCE]
        if not matches:
            raise AgentOutputError(f"key level {raw['type']} {price} does not occur in reports")
        confidence = raw.get("confidence")
        if confidence not in CONFIDENCES:
            raise AgentOutputError(f"invalid confidence: {confidence!r}")
        levels.append(Level(raw["type"], float(price), confidence, matches[0].evidence_dates, int(raw.get("seen_in_chunks", 1))))

    raw_observations = data.get("observations", [])
    if not isinstance(raw_observations, list):
        raise AgentOutputError("observations must be a list")
    observations = []
    for raw in raw_observations:
        if not isinstance(raw, dict):
            raise AgentOutputError("each observation must be an object")
        kind, statement, confidence = raw.get("kind"), raw.get("statement"), raw.get("confidence")
        if not isinstance(kind, str) or not kind.strip() or not isinstance(statement, str) or not statement.strip():
            raise AgentOutputError("observation kind and statement are required")
        if confidence not in CONFIDENCES:
            raise AgentOutputError(f"invalid confidence: {confidence!r}")
        value = raw.get("value")
        if value is not None and (isinstance(value, bool) or not isinstance(value, (int, float))):
            raise AgentOutputError("observation value must be numeric or null")
        dates = raw.get("evidence_dates", [])
        if not isinstance(dates, list) or not all(isinstance(item, str) for item in dates):
            raise AgentOutputError("observation evidence_dates must be a list of strings")
        observations.append(PatternObservation(kind, statement, float(value) if value is not None else None, tuple(dates), confidence))

    trade_signal_applicable = data.get("trade_signal_applicable")
    if trade_signal_applicable is None:
        trade_signal_applicable = False
    if not isinstance(trade_signal_applicable, bool):
        raise AgentOutputError("trade_signal_applicable must be a boolean")
    return MarketContext(
        current_regime=regime,
        dataset_understanding=_required_text(data, "dataset_understanding"),
        analysis_goal=_required_text(data, "analysis_goal"),
        research_questions=_string_list(data, "research_questions"),
        market_risk=_parse_market_risk(data.get("market_risk"), expected_risk_scope),
        trade_signal_applicable=trade_signal_applicable,
        observations=tuple(observations),
        summary=str(data.get("summary", "")),
        caveats=str(data.get("caveats", "")),
        gaps=tuple(gaps),
        key_levels=tuple(levels),
    )


def _parse_market_risk(raw: object, expected_scope: object = None) -> MarketRiskAssessment:
    if not isinstance(raw, dict):
        raise AgentOutputError("market_risk must be an object")
    scope, level = raw.get("scope"), raw.get("level")
    rationale, confidence = raw.get("rationale"), raw.get("confidence")
    if scope not in {"price", "activity", "on_chain", "dataset_behavior"}:
        raise AgentOutputError(f"invalid market_risk scope: {scope!r}")
    if expected_scope in {"price", "activity", "on_chain", "dataset_behavior"} and scope != expected_scope:
        raise AgentOutputError(f"market_risk scope {scope!r} does not match dataset scope {expected_scope!r}")
    if level not in {"low", "moderate", "high", "unknown"}:
        raise AgentOutputError(f"invalid market_risk level: {level!r}")
    if confidence not in CONFIDENCES:
        raise AgentOutputError(f"invalid market_risk confidence: {confidence!r}")
    if not isinstance(rationale, str) or not rationale.strip():
        raise AgentOutputError("market_risk rationale must be non-empty")
    return MarketRiskAssessment(scope, level, rationale.strip(), confidence)


def _required_text(data: dict, key: str) -> str:
    value = data.get(key)
    if not isinstance(value, str) or not value.strip():
        raise AgentOutputError(f"{key} must be a non-empty string")
    return value


def _string_list(data: dict, key: str) -> tuple[str, ...]:
    value = data.get(key, [])
    if not isinstance(value, list) or not value or not all(isinstance(item, str) and item.strip() for item in value):
        raise AgentOutputError(f"{key} must be a non-empty list of non-empty strings")
    return tuple(value)
