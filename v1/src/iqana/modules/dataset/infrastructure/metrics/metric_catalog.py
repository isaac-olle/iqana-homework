"""Metrics available for each supported input series."""

from iqana.modules.dataset.domain.market import MarketContext

PRICE_METRICS = (
    "return_1d", "return_7d", "return_30d", "return_90d",
    "realized_vol_7d", "realized_vol_30d", "realized_vol_90d",
    "drawdown_from_max", "dist_sma_50d", "dist_sma_200d", "rsi_14d",
    "range_pos_30d", "range_pos_90d", "trend_slope_30d", "trend_slope_90d",
    "latest_value", "mean_30d", "median_30d", "range_30d",
    "positive_return_ratio_30d",
)

VOLUME_METRICS = (
    "volume_return_7d", "volume_return_30d", "volume_sma_ratio_7d",
    "volume_sma_ratio_30d", "volume_zscore_30d", "volume_trend_slope_30d",
    "volume_spike_count_30d", "volume_contraction_count_30d",
    "volume_percentile_30d", "latest_value", "mean_30d", "median_30d",
    "range_30d",
)

GENERIC_METRICS = (
    "latest_value", "mean_7d", "mean_30d", "median_30d", "range_30d",
    "realized_vol_7d", "realized_vol_30d", "trend_slope_30d",
)

DEFAULT_WINDOWS = ("1d", "7d", "30d", "90d")


def metrics_for_series(series_type: str) -> tuple[str, ...]:
    if series_type == "price":
        return PRICE_METRICS
    if series_type == "quote_volume":
        return VOLUME_METRICS
    return GENERIC_METRICS


def metrics_for_context(context: MarketContext) -> tuple[str, ...]:
    """Return the bounded metric set declared by the dataset profile."""
    if context.series_type == "on_chain":
        profile = context.input_profile.get("document_profile", {})
        registry = profile.get("metric_registry", []) if isinstance(profile, dict) else []
        return tuple(
            item["metric"] for item in registry
            if isinstance(item, dict) and isinstance(item.get("metric"), str)
        )
    return metrics_for_series(context.series_type)
