from pathlib import Path

import pytest

from fakes import FakeFileChecker, FakeLLM, make_contexter
from iqana.modules.dataset.application.analyze import Analyze, AnalyzeInput
from iqana.modules.dataset.domain.dataset import Dataset
from iqana.modules.dataset.domain.errors import DatasetNotFoundError
from iqana.modules.dataset.domain.market import ResearchPlan


class FakePlanner:
    def __init__(self):
        self.contexts = []

    def run(self, context, feedback=None):
        self.contexts.append(context)
        return ResearchPlan(
            questions=("q",),
            assets=("BTCUSDT",),
            metrics=("return_7d",),
            windows=("7d",),
            justification={"return_7d": "recent movement"},
            not_covered=(),
        )


def test_analyze_checks_the_file_and_delegates_the_context_to_the_contexter():
    files = FakeFileChecker(exists=True)

    out = Analyze(files, make_contexter()).execute(AnalyzeInput(file=Path("x.csv")))

    assert files.checked == [Path("x.csv")]
    assert out.dataset == Dataset(path=Path("x.csv"))
    assert out.context.current_regime == "up"
    assert out.run_id


def test_analyze_fails_on_a_missing_file_and_does_not_call_the_llm():
    llm = FakeLLM()

    with pytest.raises(DatasetNotFoundError):
        Analyze(FakeFileChecker(exists=False), make_contexter(llm)).execute(
            AnalyzeInput(file=Path("nope.csv"))
        )

    assert llm.calls == []


def test_analyze_calls_the_planner_with_the_contexter_result():
    planner = FakePlanner()

    out = Analyze(FakeFileChecker(exists=True), make_contexter(), planner=planner).execute(
        AnalyzeInput(file=Path("x.csv"))
    )

    assert out.plan is not None
    assert out.plan.metrics == ("return_7d",)
    assert planner.contexts == [out.context]
