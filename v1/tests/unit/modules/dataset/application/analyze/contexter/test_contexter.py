from datetime import date, timedelta

import pytest

from fakes import FakeCandleLoader, FakeLLM, make_contexter, routing_llm
from iqana.modules.dataset.application.contexter import Contexter
from iqana.modules.dataset.infrastructure.agents.master_agent_adapter import MASTER_SYSTEM, LLMMasterAgentAdapter
from iqana.modules.dataset.infrastructure.agents.pattern_agent_adapter import PATTERN_SYSTEM, LLMPatternAgentAdapter
from iqana.modules.dataset.domain.dataset import Dataset
from iqana.modules.dataset.domain.errors import ContextError, LLMError
from pathlib import Path

DATASET = Dataset(path=Path("x.csv"))


def count(llm: FakeLLM, system: str) -> int:
    return sum(1 for s, _ in llm.calls if s == system)


def test_runs_one_pattern_agent_per_chunk_and_one_master():
    llm = FakeLLM()

    ctx = make_contexter(llm, days=600).build(DATASET)

    assert count(llm, PATTERN_SYSTEM) == 3
    assert count(llm, MASTER_SYSTEM) == 1
    assert ctx.current_regime == "up" and ctx.gaps == ()


def test_master_receives_the_last_close():
    llm = FakeLLM()

    make_contexter(llm, days=600).build(DATASET)

    master_prompt = next(p for s, p in llm.calls if s == MASTER_SYSTEM)
    assert "699.0" in master_prompt


def test_a_failing_chunk_becomes_a_gap_and_the_rest_continue():
    second_start = date(2020, 1, 1) + timedelta(days=270)

    def flaky(system, prompt):
        if system == PATTERN_SYSTEM and f"Fragment: {second_start}" in prompt:
            raise LLMError("down")
        return routing_llm(system, prompt)

    llm = FakeLLM(flaky)

    ctx = make_contexter(llm, days=600).build(DATASET)

    assert len(ctx.gaps) == 1 and str(second_start) in ctx.gaps[0]
    master_prompt = next(p for s, p in llm.calls if s == MASTER_SYSTEM)
    assert str(second_start) in master_prompt


def test_fails_when_no_chunk_can_be_analyzed():
    llm = FakeLLM("not json")

    with pytest.raises(ContextError):
        make_contexter(llm, days=600).build(DATASET)

    assert count(llm, MASTER_SYSTEM) == 0


def test_fails_on_a_dataset_without_candles():
    with pytest.raises(ContextError):
        make_contexter(days=0).build(DATASET)


def test_loads_the_dataset_path():
    loader = FakeCandleLoader(days=5)
    llm = FakeLLM()

    Contexter(loader, LLMPatternAgentAdapter(llm), LLMMasterAgentAdapter(llm)).build(DATASET)

    assert loader.loaded == [Path("x.csv")]
