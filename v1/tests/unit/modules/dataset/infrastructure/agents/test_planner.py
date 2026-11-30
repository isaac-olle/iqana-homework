import json

import pytest

from fakes import FakeLLM
from iqana.modules.dataset.infrastructure.agents.planner_adapter import LLMPlannerAdapter, PLANNER_SYSTEM
from iqana.modules.dataset.domain.errors import AgentOutputError
from iqana.modules.dataset.domain.market import MarketContext


CONTEXT = MarketContext(
    current_regime="sideways",
    key_levels=(),
    summary="stable",
    caveats="",
    gaps=(),
)


def answer(**overrides):
    base = {
        "questions": ["What is the recent return?"],
        "assets": ["BTCUSDT"],
        "metrics": ["return_7d"],
        "windows": ["7d"],
        "justification": {"return_7d": "recent movement"},
        "not_covered": [],
    }
    return json.dumps({**base, **overrides})


def test_planner_returns_a_bounded_plan():
    llm = FakeLLM(answer())

    plan = LLMPlannerAdapter(llm).run(CONTEXT)

    assert plan.metrics == ("return_7d",)
    assert plan.assets == ("BTCUSDT",)
    assert llm.calls[0][0] == PLANNER_SYSTEM


def test_planner_rejects_an_unknown_metric():
    with pytest.raises(AgentOutputError):
        LLMPlannerAdapter(FakeLLM(answer(metrics=["made_up_metric"], justification={}))).run(CONTEXT)


def test_planner_retries_invalid_json():
    answers = iter(["not json", answer()])
    plan = LLMPlannerAdapter(FakeLLM(lambda _system, _prompt: next(answers))).run(CONTEXT)

    assert plan.questions == ("What is the recent return?",)
