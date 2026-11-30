from datetime import date, timedelta
from pathlib import Path

from fakes import FakeCandleLoader
from iqana.modules.dataset.domain.candle import Candle
from iqana.modules.dataset.domain.dataset import Dataset
from iqana.modules.dataset.domain.market import ResearchPlan
from iqana.modules.dataset.infrastructure.metric_calculator import MetricCalculatorAdapter


def plan(*metrics: str, windows=("7d",)) -> ResearchPlan:
    return ResearchPlan(
        questions=("q",),
        assets=("BTCUSDT",),
        metrics=metrics,
        windows=windows,
        justification={metric: "test" for metric in metrics},
        not_covered=(),
    )


def candles(days: int = 40) -> list[Candle]:
    start = date(2020, 1, 1)
    return [Candle(start + timedelta(days=index), 100.0 + index) for index in range(days)]


def test_calculates_selected_metrics_deterministically():
    calculator = MetricCalculatorAdapter(FakeCandleLoader(days=40))

    matrix = calculator.calculate(
        Dataset(Path("prices.csv")),
        plan("return_7d", "realized_vol_7d", "trend_slope_30d", "drawdown_from_max"),
    )

    assert all(item.available for item in matrix.values)
    assert len(matrix.values) == 4
    assert matrix.values[0].metric == "return_7d"
    assert matrix.values[0].value is not None


def test_unavailable_metric_is_reported_not_fabricated():
    calculator = MetricCalculatorAdapter(FakeCandleLoader(days=40))

    matrix = calculator.calculate(Dataset(Path("prices.csv")), plan("future_metric"))

    assert matrix.values[0].available is False
    assert matrix.values[0].value is None
    assert "not implemented" in (matrix.values[0].reason or "")


def test_insufficient_history_is_reported():
    calculator = MetricCalculatorAdapter(FakeCandleLoader(days=3))

    matrix = calculator.calculate(Dataset(Path("prices.csv")), plan("return_7d"))

    assert matrix.values[0].available is False
    assert "observations" in (matrix.values[0].reason or "")
