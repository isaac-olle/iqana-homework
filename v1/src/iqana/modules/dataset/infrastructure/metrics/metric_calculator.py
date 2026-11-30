"""Infrastructure adapter for deterministic metric calculation."""

from __future__ import annotations

import re
from datetime import timedelta

import pandas as pd

from iqana.modules.dataset.application.analyze.ports import CandleLoader
from iqana.modules.dataset.domain.dataset import Dataset
from iqana.modules.dataset.domain.market import MetricMatrix, MetricValue, ResearchPlan
from iqana.modules.dataset.infrastructure.metrics.metric_strategies import MetricStrategyFactory
from iqana.modules.dataset.infrastructure.csv_dataset_profiler import ONCHAIN_DEFINITIONS

_WINDOW = re.compile(r"^(?P<days>[1-9][0-9]*)d$")
_FIXED_METRIC_WINDOW = re.compile(r"_(?P<days>[1-9][0-9]*)d$")


class MetricCalculatorAdapter:
    """Loads candles and applies factory-selected deterministic strategies."""

    def __init__(self, loader: CandleLoader, factory: MetricStrategyFactory | None = None) -> None:
        self._loader = loader
        self._factory = factory or MetricStrategyFactory()

    def calculate(self, dataset: Dataset, plan: ResearchPlan) -> MetricMatrix:
        if dataset.series_type == "on_chain":
            return self._calculate_on_chain(dataset, plan)
        candles = self._loader.load(dataset.path)
        values: list[MetricValue] = []
        warnings: list[str] = []

        for asset in plan.assets:
            for metric in plan.metrics:
                strategy = self._factory.for_metric(metric)
                for window in self._windows_for_metric(metric, plan.windows):
                    key = (metric, asset, window)
                    if asset != "BTCUSDT":
                        values.append(self._unavailable(*key, reason="asset not available in loader"))
                        warnings.append(f"{asset}: no source configured")
                        continue
                    if strategy is None:
                        values.append(self._unavailable(*key, reason="metric strategy not implemented"))
                        warnings.append(f"{metric}: strategy not implemented")
                        continue
                    match = _WINDOW.match(window)
                    if not match:
                        values.append(self._unavailable(*key, reason="invalid window format"))
                        warnings.append(f"{window}: expected a number followed by d")
                        continue
                    try:
                        result = strategy.calculate(candles, int(match.group("days")))
                    except ValueError as exc:
                        values.append(self._unavailable(*key, reason=str(exc)))
                        warnings.append(f"{metric}/{window}: {exc}")
                    else:
                        values.append(MetricValue(metric, asset, window, result, True))

        return MetricMatrix(tuple(values), tuple(dict.fromkeys(warnings)))

    @staticmethod
    def _calculate_on_chain(dataset: Dataset, plan: ResearchPlan) -> MetricMatrix:
        parsed: list[tuple[str, str, str]] = []
        for metric in plan.metrics:
            if "::" not in metric:
                continue
            column, operation = metric.rsplit("::", 1)
            if column in ONCHAIN_DEFINITIONS and operation in {"latest", "mean_30d", "change_30d"}:
                parsed.append((metric, column, operation))
        columns = sorted({column for _, column, _ in parsed})
        if not columns:
            return MetricMatrix((), ("no registered on-chain metrics selected",))

        try:
            frame = pd.read_csv(dataset.path, usecols=[dataset.timestamp_column, *columns])
            frame[dataset.timestamp_column] = pd.to_datetime(
                frame[dataset.timestamp_column], format=dataset.timestamp_format
            )
        except (OSError, ValueError, pd.errors.ParserError, KeyError) as exc:
            return MetricMatrix((), (f"could not load on-chain metrics: {exc}",))
        frame = frame.set_index(dataset.timestamp_column).sort_index()
        if dataset.start_date:
            frame = frame[frame.index.date >= dataset.start_date]
        if dataset.end_date:
            frame = frame[frame.index.date <= dataset.end_date]
        if frame.empty:
            return MetricMatrix((), ("no on-chain rows in selected date range",))

        values: list[MetricValue] = []
        warnings: list[str] = []
        end = frame.index[-1]
        for metric, column, operation in parsed:
            series = pd.to_numeric(frame[column], errors="coerce").dropna()
            if operation == "latest":
                if series.empty:
                    result = None
                    reason = "no available observations"
                    used = 0
                    as_of = None
                elif (end - series.index[-1]).days > 7:
                    result = None
                    reason = f"latest observation is stale ({series.index[-1].date().isoformat()})"
                    used = 1
                    as_of = series.index[-1].date().isoformat()
                else:
                    result = float(series.iloc[-1])
                    reason = None
                    used = 1
                    as_of = series.index[-1].date().isoformat()
            else:
                start = end - timedelta(days=29)
                window = series[(series.index >= start) & (series.index <= end)]
                used = int(window.count())
                if used < 20:
                    result = None
                    reason = f"need at least 20 valid daily observations in 30d window; found {used}"
                    as_of = end.date().isoformat()
                elif operation == "mean_30d":
                    result = float(window.mean())
                    reason = None
                    as_of = window.index[-1].date().isoformat()
                else:
                    result = float(window.iloc[-1] - window.iloc[0])
                    reason = None
                    as_of = window.index[-1].date().isoformat()
            available = result is not None
            values.append(MetricValue(metric, "BTCUSDT", "1d" if operation == "latest" else "30d", result, available, reason, as_of, used))
            if reason:
                warnings.append(f"{metric}: {reason}")
        return MetricMatrix(tuple(values), tuple(warnings))

    @staticmethod
    def _windows_for_metric(metric: str, requested: tuple[str, ...]) -> tuple[str, ...]:
        """Use the metric's explicit horizon once; otherwise use plan horizons."""
        if metric == "latest_value" or metric.endswith("::latest"):
            return ("1d",)
        match = _FIXED_METRIC_WINDOW.search(metric)
        if not match:
            return requested
        fixed = f"{match.group('days')}d"
        return (fixed,)

    @staticmethod
    def _unavailable(metric: str, asset: str, window: str, *, reason: str) -> MetricValue:
        return MetricValue(metric, asset, window, None, False, reason)
