import json
from datetime import date, timedelta

import pytest

from fakes import FakeLLM
from iqana.modules.dataset.infrastructure.agents.pattern_agent_adapter import PATTERN_SYSTEM, LLMPatternAgentAdapter
from iqana.modules.dataset.domain.candle import Candle
from iqana.modules.dataset.domain.errors import AgentOutputError

CANDLES = [Candle(day=date(2020, 1, 1) + timedelta(days=i), close=100.0 + i) for i in range(10)]


def answer(**overrides):
    base = {
        "trend": "up",
        "levels": [
            {"type": "support", "price": 103, "evidence_dates": ["2020-01-02"], "confidence": "high"}
        ],
        "events": [{"date": "2020-01-05", "type": "spike", "note": "jump"}],
        "notes": "n",
    }
    return json.dumps({**base, **overrides})


def test_parses_the_report_and_sends_role_and_data():
    llm = FakeLLM(answer())

    report = LLMPatternAgentAdapter(llm).run(CANDLES)

    assert (report.start, report.end, report.trend) == (date(2020, 1, 1), date(2020, 1, 10), "up")
    assert report.levels[0].price == 103 and report.levels[0].type == "support"
    assert report.events[0].type == "spike"
    system, prompt = llm.calls[0]
    assert system == PATTERN_SYSTEM
    assert "2020-01-01,100.0" in prompt and "2020-01-10,109.0" in prompt


def test_accepts_json_wrapped_in_a_code_fence():
    report = LLMPatternAgentAdapter(FakeLLM(f"```json\n{answer()}\n```")).run(CANDLES)

    assert report.trend == "up"


def test_retries_once_on_invalid_output():
    answers = iter(["no json", answer()])
    llm = FakeLLM(lambda s, p: next(answers))

    assert LLMPatternAgentAdapter(llm).run(CANDLES).trend == "up"
    assert len(llm.calls) == 2


def test_rejects_an_invented_level_outside_the_price_range():
    bad = answer(levels=[{"type": "support", "price": 500, "evidence_dates": [], "confidence": "low"}])

    with pytest.raises(AgentOutputError):
        LLMPatternAgentAdapter(FakeLLM(bad)).run(CANDLES)


def test_rejects_an_invalid_trend():
    with pytest.raises(AgentOutputError):
        LLMPatternAgentAdapter(FakeLLM(answer(trend="enlaire"))).run(CANDLES)
