"""Results of the contexter agents."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date

TRENDS = ("up", "down", "sideways", "unknown")
CONFIDENCES = ("low", "medium", "high")


@dataclass(frozen=True)
class Level:
    type: str
    price: float
    confidence: str
    evidence_dates: tuple[str, ...] = ()
    seen_in_chunks: int = 1


@dataclass(frozen=True)
class Event:
    date: str
    type: str
    note: str


@dataclass(frozen=True)
class PatternObservation:
    """A model-selected, evidence-grounded observation for one fragment."""

    kind: str
    statement: str
    value: float | None = None
    evidence_dates: tuple[str, ...] = ()
    confidence: str = "medium"


@dataclass(frozen=True)
class MarketRiskAssessment:
    """Evidence-bounded risk reading for the kind of series analyzed."""

    scope: str
    level: str
    rationale: str
    confidence: str


@dataclass(frozen=True)
class PatternReport:
    """Patterns detected in a chunk of the series."""

    start: date
    end: date
    trend: str
    levels: tuple[Level, ...]
    events: tuple[Event, ...]
    notes: str
    observations: tuple[PatternObservation, ...] = ()


@dataclass(frozen=True)
class MarketContext:
    """Global market reading: what the planner and the reporter will read."""

    current_regime: str
    observations: tuple[PatternObservation, ...] = ()
    summary: str = ""
    caveats: str = ""
    gaps: tuple[str, ...] = ()  # chunks that could not be analyzed
    # Kept as a compatibility field for callers that model support/resistance
    # levels separately from the newer evidence-grounded observations.
    key_levels: tuple[Level, ...] = ()
    asset: str | None = None
    series_type: str = "price"
    dataset_understanding: str = ""
    analysis_goal: str = ""
    research_questions: tuple[str, ...] = ()
    input_profile: dict[str, object] = field(default_factory=dict)
    report_objective: str = ""
    market_risk: MarketRiskAssessment | None = None
    trade_signal_applicable: bool = True


@dataclass(frozen=True)
class ResearchPlan:
    """A bounded, data-grounded research plan produced by the planner agent."""

    questions: tuple[str, ...]
    assets: tuple[str, ...]
    metrics: tuple[str, ...]
    windows: tuple[str, ...]
    justification: dict[str, str]
    not_covered: tuple[str, ...]


@dataclass(frozen=True)
class MetricValue:
    """One reproducible metric result, including unavailable states."""

    metric: str
    asset: str
    window: str
    value: float | None
    available: bool
    reason: str | None = None
    as_of: str | None = None
    observations: int | None = None


@dataclass(frozen=True)
class MetricMatrix:
    """The deterministic result set requested by one research plan."""

    values: tuple[MetricValue, ...]
    warnings: tuple[str, ...] = ()


@dataclass(frozen=True)
class Evidence:
    metric: str
    asset: str
    window: str
    value: float


@dataclass(frozen=True)
class DataAnalysis:
    """Structured interpretation of the deterministic metric matrix."""

    next_candle_prediction: str | None
    buy: bool | None
    confidence: float
    summary: str
    evidence: tuple[Evidence, ...]
    risks: tuple[str, ...]
    conditions: tuple[str, ...]
    signal: str | None = "unknown"
    missing_evidence: tuple[str, ...] = ()
    requested_metrics: tuple[str, ...] = ()
    confidence_basis: str = ""
    metric_interpretations: tuple[str, ...] = ()


@dataclass(frozen=True)
class Insight:
    title: str
    statement: str
    evidence: tuple[Evidence, ...]


@dataclass(frozen=True)
class InsightReport:
    headline: str
    insights: tuple[Insight, ...]
    signal_explanation: str
    contradictions: tuple[str, ...]
    risks: tuple[str, ...]
    conditions_to_reconsider: tuple[str, ...]
    follow_up_questions: tuple[str, ...]


@dataclass(frozen=True)
class FinalReport:
    executive_summary: str
    context: str
    metrics_summary: str
    prediction_and_signal: str | None
    analysis: str
    risks_and_limitations: tuple[str, ...]
    follow_up: tuple[str, ...]


@dataclass(frozen=True)
class ReviewRequest:
    stage: str
    objective: str
    input_data: dict
    output_data: dict
    checks: tuple[str, ...]


@dataclass(frozen=True)
class ReviewResult:
    stage: str
    accepted: bool
    objections: tuple[str, ...]
    risks: tuple[str, ...]
    required_changes: tuple[str, ...]
