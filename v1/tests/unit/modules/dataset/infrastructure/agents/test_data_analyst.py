import json

import pytest

from fakes import FakeLLM
from iqana.modules.dataset.infrastructure.agents.data_analyst_adapter import DATA_ANALYST_SYSTEM, LLMDataAnalystAdapter
from iqana.modules.dataset.domain.errors import AgentOutputError
from iqana.modules.dataset.domain.market import MarketContext, MetricMatrix, MetricValue, ResearchPlan


CONTEXT = MarketContext("up", (), "context", "", ())
PLAN = ResearchPlan(("q",), ("BTCUSDT",), ("return_7d",), ("7d",), {"return_7d": "recent"}, ())
METRICS = MetricMatrix((MetricValue("return_7d", "BTCUSDT", "7d", 0.1, True),))


def answer(**overrides):
    base = {
        "next_candle_prediction": "up",
        "buy": True,
        "confidence": 0.7,
        "confidence_basis": "One available return metric supports the direction; no independent confirmation was selected.",
        "summary": "positive momentum",
        "metric_interpretations": ["return_7d: the positive value indicates gains over the last seven days."],
        "evidence": [{"metric": "return_7d", "asset": "BTCUSDT", "window": "7d", "value": 0.1}],
        "risks": ["volatility"],
        "conditions": ["momentum remains positive"],
    }
    return json.dumps({**base, **overrides})


def test_data_analyst_returns_a_grounded_signal():
    llm = FakeLLM(answer())

    analysis = LLMDataAnalystAdapter(llm).run(CONTEXT, PLAN, METRICS)

    assert analysis.next_candle_prediction == "up"
    assert analysis.buy is True
    assert analysis.evidence[0].value == 0.1
    assert llm.calls[0][0] == DATA_ANALYST_SYSTEM


def test_data_analyst_rejects_fabricated_evidence():
    fabricated = {
        "metric": "return_30d",
        "asset": "BTCUSDT",
        "window": "30d",
        "value": 0.5,
    }
    with pytest.raises(AgentOutputError):
        LLMDataAnalystAdapter(FakeLLM(answer(evidence=[fabricated]))).run(CONTEXT, PLAN, METRICS)


def test_data_analyst_can_request_a_bounded_drilldown_when_evidence_is_insufficient():
    response = answer(
        signal="unknown",
        buy=False,
        confidence=0.25,
        confidence_basis="Evidence is insufficient and the selected return metric needs a short-horizon comparison.",
        summary="The selected metrics do not establish a short-term direction.",
        evidence=[],
        missing_evidence=["short-term momentum"],
        requested_metrics=["return_1d"],
    )

    analysis = LLMDataAnalystAdapter(FakeLLM(response)).run(CONTEXT, PLAN, METRICS)

    assert analysis.signal == "unknown"
    assert analysis.buy is False
    assert analysis.requested_metrics == ("return_1d",)
