"""Deterministic metric strategies.

These strategies only transform daily candles. They never call an LLM and
therefore remain straightforward to test with known price series.
"""

from __future__ import annotations

import math
import statistics
from typing import Protocol, Sequence

from iqana.modules.dataset.domain.candle import Candle


class MetricStrategy(Protocol):
    name: str

    def calculate(self, candles: Sequence[Candle], window_days: int) -> float:
        ...


def _window_prices(candles: Sequence[Candle], window_days: int) -> list[float]:
    if window_days < 1:
        raise ValueError("window must be positive")
    if len(candles) < window_days + 1:
        raise ValueError(f"need at least {window_days + 1} observations")
    return [c.close for c in candles[-(window_days + 1) :]]


class ReturnStrategy:
    name = "return"

    def calculate(self, candles: Sequence[Candle], window_days: int) -> float:
        prices = _window_prices(candles, window_days)
        return prices[-1] / prices[0] - 1.0


class RealizedVolatilityStrategy:
    name = "realized_vol"

    def calculate(self, candles: Sequence[Candle], window_days: int) -> float:
        prices = _window_prices(candles, window_days)
        returns = [current / previous - 1.0 for previous, current in zip(prices, prices[1:])]
        if len(returns) < 2:
            raise ValueError("need at least two returns")
        # Daily volatility, not annualized: the unit is explicit in the report.
        return statistics.stdev(returns)


class TrendSlopeStrategy:
    name = "trend_slope"

    def calculate(self, candles: Sequence[Candle], window_days: int) -> float:
        prices = _window_prices(candles, window_days)
        logs = [math.log(price) for price in prices]
        x_mean = (len(logs) - 1) / 2
        y_mean = statistics.mean(logs)
        denominator = sum((index - x_mean) ** 2 for index in range(len(logs)))
        return sum((index - x_mean) * (value - y_mean) for index, value in enumerate(logs)) / denominator


class DrawdownStrategy:
    name = "drawdown_from_max"

    def calculate(self, candles: Sequence[Candle], window_days: int) -> float:
        prices = _window_prices(candles, window_days)
        maximum = max(prices)
        return prices[-1] / maximum - 1.0


class DistanceToSmaStrategy:
    name = "dist_sma"

    def calculate(self, candles: Sequence[Candle], window_days: int) -> float:
        prices = _window_prices(candles, window_days)
        sma = statistics.mean(prices[:-1])
        return prices[-1] / sma - 1.0


class RsiStrategy:
    name = "rsi"

    def calculate(self, candles: Sequence[Candle], window_days: int) -> float:
        prices = _window_prices(candles, window_days)
        changes = [current - previous for previous, current in zip(prices, prices[1:])]
        gains = [change for change in changes if change > 0]
        losses = [-change for change in changes if change < 0]
        average_gain = sum(gains) / window_days
        average_loss = sum(losses) / window_days
        if average_loss == 0:
            return 100.0 if average_gain > 0 else 50.0
        relative_strength = average_gain / average_loss
        return 100.0 - (100.0 / (1.0 + relative_strength))


class RangePositionStrategy:
    name = "range_pos"

    def calculate(self, candles: Sequence[Candle], window_days: int) -> float:
        prices = _window_prices(candles, window_days)
        low, high = min(prices), max(prices)
        if high == low:
            return 0.5
        return (prices[-1] - low) / (high - low)


class LatestValueStrategy:
    name = "latest_value"

    def calculate(self, candles: Sequence[Candle], window_days: int) -> float:
        if not candles:
            raise ValueError("need at least one observation")
        return candles[-1].close


class MeanStrategy:
    name = "mean"

    def calculate(self, candles: Sequence[Candle], window_days: int) -> float:
        return statistics.mean(_window_prices(candles, window_days)[1:])


class MedianStrategy:
    name = "median"

    def calculate(self, candles: Sequence[Candle], window_days: int) -> float:
        return statistics.median(_window_prices(candles, window_days)[1:])


class RangeStrategy:
    name = "range"

    def calculate(self, candles: Sequence[Candle], window_days: int) -> float:
        values = _window_prices(candles, window_days)[1:]
        return max(values) - min(values)


class PositiveRatioStrategy:
    name = "positive_return_ratio"

    def calculate(self, candles: Sequence[Candle], window_days: int) -> float:
        values = _window_prices(candles, window_days)
        returns = [current / previous - 1.0 for previous, current in zip(values, values[1:])]
        return sum(value > 0 for value in returns) / len(returns)


class SmaRatioStrategy:
    name = "sma_ratio"

    def calculate(self, candles: Sequence[Candle], window_days: int) -> float:
        values = _window_prices(candles, window_days)[1:]
        return values[-1] / statistics.mean(values) - 1.0


class ZScoreStrategy:
    name = "zscore"

    def calculate(self, candles: Sequence[Candle], window_days: int) -> float:
        values = _window_prices(candles, window_days)[1:]
        deviation = statistics.stdev(values) if len(values) > 1 else 0.0
        if deviation == 0:
            return 0.0
        return (values[-1] - statistics.mean(values)) / deviation


class PercentileStrategy:
    name = "percentile"

    def calculate(self, candles: Sequence[Candle], window_days: int) -> float:
        values = sorted(_window_prices(candles, window_days)[1:])
        current = values[-1]
        return sum(value <= current for value in values) / len(values)


class SpikeCountStrategy:
    name = "spike_count"

    def calculate(self, candles: Sequence[Candle], window_days: int) -> float:
        values = _window_prices(candles, window_days)[1:]
        average = statistics.mean(values)
        deviation = statistics.stdev(values) if len(values) > 1 else 0.0
        if deviation == 0:
            return 0.0
        return float(sum(value > average + 2 * deviation for value in values))


class ContractionCountStrategy:
    name = "contraction_count"

    def calculate(self, candles: Sequence[Candle], window_days: int) -> float:
        values = _window_prices(candles, window_days)[1:]
        average = statistics.mean(values)
        deviation = statistics.stdev(values) if len(values) > 1 else 0.0
        if deviation == 0:
            return 0.0
        return float(sum(value < average - deviation for value in values))


class MetricStrategyFactory:
    """Maps registry names to deterministic calculation strategies."""

    def __init__(self) -> None:
        self._strategies: dict[str, MetricStrategy] = {
            "return": ReturnStrategy(),
            "realized_vol": RealizedVolatilityStrategy(),
            "trend_slope": TrendSlopeStrategy(),
            "drawdown_from_max": DrawdownStrategy(),
            "dist_sma": DistanceToSmaStrategy(),
            "rsi": RsiStrategy(),
            "range_pos": RangePositionStrategy(),
            "latest_value": LatestValueStrategy(),
            "mean": MeanStrategy(),
            "median": MedianStrategy(),
            "range": RangeStrategy(),
            "positive_return_ratio": PositiveRatioStrategy(),
            "sma_ratio": SmaRatioStrategy(),
            "zscore": ZScoreStrategy(),
            "percentile": PercentileStrategy(),
            "spike_count": SpikeCountStrategy(),
            "contraction_count": ContractionCountStrategy(),
        }

    def for_metric(self, metric: str) -> MetricStrategy | None:
        prefix = metric.rsplit("_", 1)[0] if metric.rsplit("_", 1)[-1].endswith("d") else metric
        if metric.startswith("return_"):
            return self._strategies["return"]
        if metric.startswith("realized_vol_"):
            return self._strategies["realized_vol"]
        if metric.startswith("trend_slope_"):
            return self._strategies["trend_slope"]
        if metric.startswith("dist_sma_"):
            return self._strategies["dist_sma"]
        if metric.startswith("rsi_"):
            return self._strategies["rsi"]
        if metric.startswith("range_pos_"):
            return self._strategies["range_pos"]
        if metric == "drawdown_from_max":
            return self._strategies["drawdown_from_max"]
        if metric == "latest_value":
            return self._strategies["latest_value"]
        for prefix in ("mean", "median", "range", "positive_return_ratio", "sma_ratio", "zscore", "percentile", "spike_count"):
            if metric.startswith(f"{prefix}_"):
                return self._strategies[prefix]
        if metric.startswith("contraction_count_"):
            return self._strategies["contraction_count"]
        if metric.startswith("volume_return_"):
            return self._strategies["return"]
        if metric.startswith("volume_sma_ratio_"):
            return self._strategies["sma_ratio"]
        if metric.startswith("volume_zscore_"):
            return self._strategies["zscore"]
        if metric.startswith("volume_percentile_"):
            return self._strategies["percentile"]
        if metric.startswith("volume_spike_count_"):
            return self._strategies["spike_count"]
        if metric.startswith("volume_contraction_count_"):
            return self._strategies["contraction_count"]
        if metric.startswith("volume_trend_slope_"):
            return self._strategies["trend_slope"]
        return None
