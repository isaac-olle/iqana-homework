import json

import pytest

from fakes import FakeLLM
from iqana.modules.dataset.infrastructure.agents.insight_generator_adapter import (
    INSIGHT_GENERATOR_SYSTEM,
    LLMInsightGeneratorAdapter,
)
from iqana.modules.dataset.domain.errors import AgentOutputError
from iqana.modules.dataset.domain.market import (
    DataAnalysis,
    Evidence,
    MarketContext,
    MetricMatrix,
    MetricValue,
    ResearchPlan,
)


CONTEXT = MarketContext("up", (), "context", "", ())
PLAN = ResearchPlan(("q",), ("BTCUSDT",), ("return_7d",), ("7d",), {"return_7d": "recent"}, ())
METRICS = MetricMatrix((MetricValue("return_7d", "BTCUSDT", "7d", 0.1, True),))
ANALYSIS = DataAnalysis("up", True, 0.7, "positive", (Evidence("return_7d", "BTCUSDT", "7d", 0.1),), (), ())


def answer(**overrides):
    base = {
        "headline": "Positive short-term setup",
        "insights": [
            {
                "title": "Recent momentum",
                "statement": "The recent return is positive.",
                "evidence": [
                    {"metric": "return_7d", "asset": "BTCUSDT", "window": "7d", "value": 0.1}
                ],
            }
        ],
        "signal_explanation": "The analyst signal is supported by recent momentum.",
        "contradictions": [],
        "risks": ["volatility"],
        "conditions_to_reconsider": ["return turns negative"],
        "follow_up_questions": [],
    }
    return json.dumps({**base, **overrides})


def test_generates_grounded_insights():
    llm = FakeLLM(answer())

    report = LLMInsightGeneratorAdapter(llm).run(CONTEXT, PLAN, METRICS, ANALYSIS)

    assert report.headline == "Positive short-term setup"
    assert report.insights[0].evidence[0].value == 0.1
    assert llm.calls[0][0] == INSIGHT_GENERATOR_SYSTEM


def test_rejects_insight_evidence_not_in_matrix():
    bad = {
        "metric": "return_30d",
        "asset": "BTCUSDT",
        "window": "30d",
        "value": 0.5,
    }
    with pytest.raises(AgentOutputError):
        LLMInsightGeneratorAdapter(FakeLLM(answer(insights=[{"title": "x", "statement": "y", "evidence": [bad]}]))).run(
            CONTEXT, PLAN, METRICS, ANALYSIS
        )
