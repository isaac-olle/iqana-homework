import json
from datetime import date

import pytest

from fakes import FakeLLM
from iqana.modules.dataset.infrastructure.agents.master_agent_adapter import MASTER_SYSTEM, LLMMasterAgentAdapter
from iqana.modules.dataset.domain.candle import Candle
from iqana.modules.dataset.domain.errors import AgentOutputError
from iqana.modules.dataset.domain.market import Level, PatternReport

REPORTS = [
    PatternReport(
        start=date(2020, 1, 1),
        end=date(2020, 10, 1),
        trend="up",
        levels=(Level("support", 100.0, "high", ("2020-02-01",)),),
        events=(),
        notes="",
    )
]
LAST = Candle(day=date(2020, 10, 1), close=120.0)


def answer(**overrides):
    base = {
        "dataset_understanding": "A daily BTC price series.",
        "analysis_goal": "Describe the price regime and support a cautious directional research stance.",
        "research_questions": ["Has the trend persisted?", "How does recent volatility compare with the broader period?"],
        "market_risk": {"scope": "price", "level": "moderate", "rationale": "limited price evidence", "confidence": "low"},
        "current_regime": "up",
        "key_levels": [{"type": "support", "price": 101, "seen_in_chunks": 2, "confidence": "high"}],
        "summary": "summary",
        "caveats": "warning",
    }
    return json.dumps({**base, **overrides})


def test_builds_the_context_and_sends_role_reports_last_close_and_gaps():
    llm = FakeLLM(answer())

    ctx = LLMMasterAgentAdapter(llm).run(REPORTS, LAST, ["2021-01-01 to 2021-10-01"])

    assert ctx.current_regime == "up" and ctx.summary == "summary"
    assert ctx.key_levels[0].price == 101 and ctx.key_levels[0].seen_in_chunks == 2
    assert ctx.gaps == ("2021-01-01 to 2021-10-01",)
    system, prompt = llm.calls[0]
    assert system == MASTER_SYSTEM
    assert "last_close" in prompt and "120.0" in prompt and "2021-01-01 to 2021-10-01" in prompt


def test_rejects_a_level_that_is_not_in_any_report():
    bad = answer(key_levels=[{"type": "support", "price": 150, "seen_in_chunks": 1, "confidence": "low"}])

    with pytest.raises(AgentOutputError):
        LLMMasterAgentAdapter(FakeLLM(bad)).run(REPORTS, LAST, [])


def test_rejects_a_level_of_the_wrong_type():
    bad = answer(key_levels=[{"type": "resistance", "price": 100, "seen_in_chunks": 1, "confidence": "low"}])

    with pytest.raises(AgentOutputError):
        LLMMasterAgentAdapter(FakeLLM(bad)).run(REPORTS, LAST, [])


def test_rejects_an_invalid_regime():
    with pytest.raises(AgentOutputError):
        LLMMasterAgentAdapter(FakeLLM(answer(current_regime="boom"))).run(REPORTS, LAST, [])
