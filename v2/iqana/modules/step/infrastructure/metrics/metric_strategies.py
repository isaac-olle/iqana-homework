"""Deterministic strategies for the measurement operations supported by v2."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Protocol

import pandas as pd


@dataclass(frozen=True)
class MetricResult:
    value: float | list[float] | None
    details: dict[str, object] = field(default_factory=dict)


class MetricStrategy(Protocol):
    def calculate(self, values: pd.Series) -> MetricResult: ...


class FirstLastStrategy:
    def calculate(self, values: pd.Series) -> MetricResult:
        if values.empty:
            return MetricResult(None)
        return MetricResult([float(values.iloc[0]), float(values.iloc[-1])])


class LastStrategy:
    def calculate(self, values: pd.Series) -> MetricResult:
        return MetricResult(float(values.iloc[-1]) if not values.empty else None)


class RangeStrategy:
    def calculate(self, values: pd.Series) -> MetricResult:
        if values.empty:
            return MetricResult(None)
        minimum_at = values.idxmin()
        maximum_at = values.idxmax()
        return MetricResult(
            [float(values.loc[minimum_at]), float(values.loc[maximum_at])],
            details={"extreme_dates": {
                "min": minimum_at.date().isoformat(),
                "max": maximum_at.date().isoformat(),
            }},
        )


class MeanStrategy:
    def calculate(self, values: pd.Series) -> MetricResult:
        return MetricResult(float(values.mean()) if not values.empty else None)


class SumStrategy:
    def calculate(self, values: pd.Series) -> MetricResult:
        return MetricResult(float(values.sum()) if not values.empty else None)


class ChangePctStrategy:
    def calculate(self, values: pd.Series) -> MetricResult:
        if values.empty:
            return MetricResult(None)
        first = values.iloc[0]
        return MetricResult(float(100 * (values.iloc[-1] / first - 1)) if first else None)


class MetricStrategyFactory:
    """Maps validated measurement operations to deterministic strategies."""

    def __init__(self) -> None:
        self._strategies: dict[str, MetricStrategy] = {
            "first_last": FirstLastStrategy(),
            "last": LastStrategy(),
            "range": RangeStrategy(),
            "mean": MeanStrategy(),
            "sum": SumStrategy(),
            "change_pct": ChangePctStrategy(),
        }

    def for_operation(self, operation: str) -> MetricStrategy:
        try:
            return self._strategies[operation]
        except KeyError as exc:
            raise ValueError(f"Unknown operation: {operation}") from exc
