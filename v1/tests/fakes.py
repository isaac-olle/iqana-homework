"""Test doubles for the ports and helpers to assemble the pipeline."""

from __future__ import annotations

import json
from datetime import date, timedelta
from pathlib import Path
from typing import Callable

from iqana.modules.dataset.application.contexter import Contexter
from iqana.modules.dataset.infrastructure.agents.master_agent_adapter import LLMMasterAgentAdapter
from iqana.modules.dataset.infrastructure.agents.pattern_agent_adapter import LLMPatternAgentAdapter
from iqana.modules.dataset.domain.candle import Candle

PATTERN_JSON = json.dumps({"trend": "up", "levels": [], "events": [], "notes": ""})
MASTER_JSON = json.dumps({
    "dataset_understanding": "A daily price series.",
    "analysis_goal": "Describe the price regime and support a cautious directional research stance.",
    "research_questions": ["Has the trend persisted?", "How does recent volatility compare with the broader period?"],
    "market_risk": {"scope": "price", "level": "moderate", "rationale": "limited price evidence", "confidence": "low"},
    "current_regime": "up", "key_levels": [], "summary": "ok", "caveats": "",
})


def routing_llm(system: str, prompt: str) -> str:
    """Answer with the valid JSON of the agent matching the role."""
    return MASTER_JSON if '"current_regime"' in system else PATTERN_JSON


class FakeFileChecker:
    def __init__(self, exists: bool = True) -> None:
        self._exists = exists
        self.checked: list[Path] = []

    def exists(self, path: Path) -> bool:
        self.checked.append(path)
        return self._exists


class FakeLLM:
    """`answer` is a fixed text or a function (system, prompt) -> text."""

    def __init__(self, answer: str | Callable[[str, str], str] = routing_llm) -> None:
        self._answer = answer
        self.calls: list[tuple[str, str]] = []

    def complete(self, system: str, prompt: str) -> str:
        self.calls.append((system, prompt))
        return self._answer(system, prompt) if callable(self._answer) else self._answer


class FakeCandleLoader:
    def __init__(self, days: int = 10) -> None:
        self._days = days
        self.loaded: list[Path] = []

    def load(self, path: Path) -> list[Candle]:
        self.loaded.append(path)
        start = date(2020, 1, 1)
        return [Candle(day=start + timedelta(days=i), close=100.0 + i) for i in range(self._days)]


def make_contexter(llm: FakeLLM | None = None, days: int = 10) -> Contexter:
    llm = llm or FakeLLM()
    return Contexter(FakeCandleLoader(days), LLMPatternAgentAdapter(llm), LLMMasterAgentAdapter(llm))
