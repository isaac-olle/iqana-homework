"""LLM adapter for pattern analysis of one series chunk."""

from __future__ import annotations

import json
from typing import Sequence

from iqana.shared.infrastructure.agent_json import ask_json
from iqana.shared.application.ports import AgentGateway
from iqana.modules.dataset.domain.candle import Candle
from iqana.modules.dataset.domain.errors import AgentOutputError
from iqana.modules.dataset.domain.market import (
    CONFIDENCES,
    TRENDS,
    Event,
    Level,
    PatternReport,
    PatternObservation,
)

PATTERN_SYSTEM = """\
You are a technical analyst who detects patterns in a daily closing-price
series. You will receive a fragment of the series as (date, close) pairs.

Describe only what you can support from the supplied values. Do not compute
technical indicators, make predictions, or give buy/sell recommendations.
Do not use price-specific concepts for non-price series. Read the fragment at
multiple scales: its broad direction, shorter swings, range/consolidation,
turning points, unusually large moves, and changes in pace or dispersion.
Select the most useful quick insights rather than narrating every movement.

Detect 3–7 distinct, decision-useful observations when the data supports them.
Prefer specific comparisons (earlier vs later part, size/duration of a move,
repeated behavior) and cite the dates that demonstrate the comparison. The
observation kind is free text, not a fixed registry. Explain uncertainty when
the sample is short, noisy, or lacks enough context; never fill space with
generic market commentary.

Rules:
- Any price or date you cite must come from the fragment. Never invent any.
- Levels are approximate: round them and give the dates that support them.
- State your confidence (low, medium, high). If the fragment does not allow any
  conclusion, say so.

Reply with JSON only:
{
  "trend": "up|down|sideways",
  "levels": [{"type": "support|resistance", "price": 0,
              "confidence": "low|medium|high",
              "evidence_dates": ["YYYY-MM-DD"]}],
  "events": [{"date": "YYYY-MM-DD", "type": "", "note": ""}],
  "observations": [{"kind": "", "statement": "", "value": null,
                     "evidence_dates": ["YYYY-MM-DD"],
                     "confidence": "low|medium|high"}],
  "notes": ""
}
"""

# A level outside the chunk's price range (± this margin) is invented.
PRICE_MARGIN = 0.05


class LLMPatternAgentAdapter:
    def __init__(self, llm: AgentGateway, attempts: int = 2) -> None:
        self._llm = llm
        self._attempts = attempts

    def run(
        self,
        candles: Sequence[Candle],
        *,
        series_type: str = "price",
        dataset_profile: dict[str, object] | None = None,
    ) -> PatternReport:
        start, end = candles[0].day, candles[-1].day
        low = min(c.close for c in candles)
        high = max(c.close for c in candles)
        rows = "\n".join(f"{c.day},{c.close}" for c in candles)
        label = "closing price" if series_type == "price" else series_type.replace("_", " ")
        profile = json.dumps(dataset_profile or {}, ensure_ascii=False)
        prompt = (
            f"This is a {label} series. Fragment: {start} to {end} ({len(candles)} days)\n"
            f"Dataset profile and report objective: {profile}\n"
            "Analyze this fragment in service of the report objective in the profile. "
            "Respect its stated limits; a fragment-level pattern is evidence, not a final conclusion.\n"
            f"date,value\n{rows}"
        )
        system = PATTERN_SYSTEM if series_type == "price" else PATTERN_SYSTEM.replace(
            "technical analyst who detects patterns in a daily closing-price series",
            f"technical analyst who detects patterns in a daily {label} series",
        ).replace(
            "support and resistance levels: price zones where the price bounced or stalled",
            "recurring value zones where the series bounced or stalled",
        )
        if series_type != "price":
            system = system.replace(
                "Levels are approximate: round them and give the dates that support them.",
                "Do not report support or resistance levels for a non-price series.",
            )
        return ask_json(
            self._llm,
            system,
            prompt,
            lambda data: parse_report(
                data,
                start,
                end,
                low,
                high,
                value_bounds=(low, high) if series_type == "price" else None,
            ),
            self._attempts,
        )


def parse_report(data: dict, start, end, low: float, high: float, *, value_bounds: tuple[float, float] | None = None) -> PatternReport:
    trend = data.get("trend")
    if trend not in TRENDS:
        raise AgentOutputError(f"invalid trend: {trend!r}")

    raw_levels = data.get("levels", [])
    if value_bounds is None and raw_levels:
        raise AgentOutputError("support/resistance levels are only valid for a price series")
    levels: list[Level] = []
    for raw in raw_levels:
        if not isinstance(raw, dict) or raw.get("type") not in {"support", "resistance"}:
            raise AgentOutputError("each level must be a support or resistance object")
        price = raw.get("price")
        if isinstance(price, bool) or not isinstance(price, (int, float)):
            raise AgentOutputError("level price must be numeric")
        if value_bounds and not low * (1 - PRICE_MARGIN) <= price <= high * (1 + PRICE_MARGIN):
            raise AgentOutputError(f"level price {price} outside the chunk range [{low}, {high}]")
        confidence = raw.get("confidence")
        if confidence not in CONFIDENCES:
            raise AgentOutputError(f"invalid confidence: {confidence!r}")
        dates = raw.get("evidence_dates", [])
        if not isinstance(dates, list):
            raise AgentOutputError("level evidence_dates must be a list")
        levels.append(Level(raw["type"], float(price), confidence, tuple(str(d) for d in dates)))

    raw_events = data.get("events", [])
    events: list[Event] = []
    for raw in raw_events:
        if not isinstance(raw, dict) or not all(isinstance(raw.get(key), str) for key in ("date", "type", "note")):
            raise AgentOutputError("each event requires date, type and note")
        events.append(Event(raw["date"], raw["type"], raw["note"]))

    raw_observations = data.get("observations", [])
    if not isinstance(raw_observations, list):
        raise AgentOutputError("observations must be a list")
    observations = []
    for raw in raw_observations:
        if not isinstance(raw, dict):
            raise AgentOutputError("each observation must be an object")
        kind, statement = raw.get("kind"), raw.get("statement")
        if not isinstance(kind, str) or not kind.strip():
            raise AgentOutputError("observation kind must be a non-empty string")
        if not isinstance(statement, str) or not statement.strip():
            raise AgentOutputError("observation statement must be a non-empty string")
        if raw.get("confidence") not in CONFIDENCES:
            raise AgentOutputError(f"invalid confidence: {raw.get('confidence')!r}")
        value = raw.get("value")
        if value is not None and (isinstance(value, bool) or not isinstance(value, (int, float))):
            raise AgentOutputError(f"observation value must be numeric or null: {value!r}")
        if value is not None and value_bounds and not low * (1 - PRICE_MARGIN) <= value <= high * (1 + PRICE_MARGIN):
            raise AgentOutputError(f"observation value {value} outside the chunk range [{low}, {high}]")
        dates = raw.get("evidence_dates", [])
        if not isinstance(dates, list):
            raise AgentOutputError("observation evidence_dates must be a list")
        observations.append(PatternObservation(kind, statement, float(value) if value is not None else None, tuple(str(d) for d in dates), raw["confidence"]))
    return PatternReport(start, end, trend, tuple(levels), tuple(events), str(data.get("notes", "")), tuple(observations))
