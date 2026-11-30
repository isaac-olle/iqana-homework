import json

from fakes import FakeCandleLoader
from iqana.modules.dataset.application.contexter import Contexter
from iqana.modules.dataset.infrastructure.agents.master_agent_adapter import MASTER_SYSTEM, LLMMasterAgentAdapter
from iqana.modules.dataset.infrastructure.agents.pattern_agent_adapter import PATTERN_SYSTEM, LLMPatternAgentAdapter
from iqana.modules.dataset.infrastructure.mock_llm_client import MockLLMClient
from iqana.modules.dataset.domain.dataset import Dataset
from pathlib import Path


def test_returns_json_for_each_agent_role():
    mock = MockLLMClient()

    assert json.loads(mock.complete(PATTERN_SYSTEM, "x"))["trend"] == "sideways"
    assert json.loads(mock.complete(MASTER_SYSTEM, "x"))["current_regime"] == "sideways"


def test_the_whole_pipeline_runs_offline_with_the_mock():
    mock = MockLLMClient()
    contexter = Contexter(FakeCandleLoader(days=600), LLMPatternAgentAdapter(mock), LLMMasterAgentAdapter(mock))

    ctx = contexter.build(Dataset(path=Path("x.csv")))

    assert ctx.current_regime == "sideways" and ctx.gaps == ()
