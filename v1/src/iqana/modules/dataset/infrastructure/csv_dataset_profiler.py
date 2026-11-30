"""Profiles numeric columns in a source CSV for context and metric planning."""

from __future__ import annotations

from pathlib import Path

import pandas as pd

from iqana.modules.dataset.domain.dataset import Dataset
from iqana.modules.dataset.domain.errors import DatasetFormatError


# Definitions are copied from the supplied data dictionary. Unknown columns are
# visible to the contexter, but are not offered as metrics until their semantics
# are documented.
ONCHAIN_DEFINITIONS: dict[str, tuple[str, str, str]] = {
    "btc_price": ("USD", "Daily BTC reference price; use only as price context for on-chain metrics", "price reference"),
    "btc_mvrv_z_score": ("ratio", "MVRV Z-score: market value relative to realized value and market-value deviation", "valuation"),
    "btc_network_value_to_transactions_signal": ("ratio", "Market capitalization divided by the 90-day mean on-chain transfer volume", "valuation and network usage"),
    "btc_adjusted_sopr": ("ratio", "Realized value divided by value at creation of spent outputs, excluding outputs younger than one hour", "profitability"),
    "btc_percent_upply_in_profit": ("fraction (0–1)", "Share of circulating supply last moved below its current price", "profitability"),
    "btc_puell_multiple": ("ratio", "Daily issuance value relative to its 365-day mean", "valuation and miner economics"),
    "btc_fear_greed_index": ("index (0–100)", "Crypto Fear & Greed sentiment index", "sentiment"),
    "btc_supply_adjusted_cdd": ("ratio", "Coin Days Destroyed divided by circulating supply", "holder behavior"),
    "hodl_bank": ("USD", "Cumulative opportunity cost of holding rather than selling", "holder behavior"),
    "reserve_risk": ("ratio", "Price divided by HODL Bank", "holder behavior and valuation"),
    "btc_realized_profit_by_lth/sth_subset_lth": ("USD", "Realized profit from coins held at least 155 days", "long-term holder behavior"),
    "btc_realized_profit_by_lth/sth_subset_sth": ("USD", "Realized profit from coins held less than 155 days", "short-term holder behavior"),
    "btc_total_transfer_volume_to_otc_desk_wallets": ("BTC", "Daily on-chain volume sent to wallets attributed to OTC desks", "network activity and flows"),
    "btc_us_spot_etf_net_flows": ("BTC", "Net daily flow into US spot Bitcoin ETFs", "institutional flows"),
    "btc_futures_open_interest_crypto_margin_perpetual": ("BTC", "Open interest of BTC-margined perpetual futures", "derivatives positioning"),
    "btc_futures_perpetual_funding_rate_mean": ("decimal rate", "Mean perpetual funding rate across exchanges; positive means longs pay shorts", "derivatives positioning"),
    "btc_stablecoin_supply_ratio_oscillator": ("z-score", "Stablecoin Supply Ratio deviation from its 200-day mean", "liquidity and valuation"),
}


class CsvDatasetProfiler:
    """Creates a per-file column catalog and a bounded on-chain metric registry."""

    def profile(self, dataset: Dataset) -> dict[str, object]:
        path = Path(dataset.path)
        try:
            frame = pd.read_csv(path)
        except (OSError, pd.errors.ParserError) as exc:
            raise DatasetFormatError(f"{path.name}: could not profile CSV: {exc}") from exc
        if dataset.timestamp_column not in frame.columns:
            raise DatasetFormatError(f"{path.name}: missing timestamp column {dataset.timestamp_column!r}")
        try:
            timestamps = pd.to_datetime(frame[dataset.timestamp_column], format=dataset.timestamp_format)
        except (TypeError, ValueError) as exc:
            raise DatasetFormatError(f"{path.name}: invalid date format: {exc}") from exc

        frame = frame.assign(__timestamp=timestamps).set_index("__timestamp").sort_index()
        if dataset.start_date:
            frame = frame[frame.index.date >= dataset.start_date]
        if dataset.end_date:
            frame = frame[frame.index.date <= dataset.end_date]
        candidate_columns = dataset.analysis_columns or (
            tuple(column for column in frame.columns if column != dataset.timestamp_column)
            if dataset.series_type == "on_chain"
            else ((dataset.asset,) if dataset.asset in frame.columns else tuple(column for column in frame.columns if column != dataset.timestamp_column))
        )
        catalog: list[dict[str, object]] = []
        numeric: dict[str, pd.Series] = {}
        for column in candidate_columns:
            if column not in frame.columns or column == dataset.timestamp_column:
                continue
            values = pd.to_numeric(frame[column], errors="coerce").dropna()
            if values.empty:
                continue
            numeric[column] = values
            catalog.append({
                "name": column,
                "observations": int(values.count()),
                "coverage": round(float(values.count()) / max(len(frame), 1), 4),
                "first_observed": values.index[0].date().isoformat(),
                "last_observed": values.index[-1].date().isoformat(),
                "latest_value": float(values.iloc[-1]),
                "minimum": float(values.min()),
                "maximum": float(values.max()),
                "meaning": ONCHAIN_DEFINITIONS.get(column, ("unknown", "Definition not registered", "unclassified"))[1],
                "unit": ONCHAIN_DEFINITIONS.get(column, ("unknown", "", ""))[0],
                "category": ONCHAIN_DEFINITIONS.get(column, ("", "", "unclassified"))[2],
            })

        end = frame.index[-1] if not frame.empty else None
        metric_registry: list[dict[str, str]] = []
        if dataset.series_type == "on_chain" and end is not None:
            for column, values in numeric.items():
                definition = ONCHAIN_DEFINITIONS.get(column)
                if definition is None or float(values.count()) / max(len(frame), 1) < 0.5:
                    continue
                unit, meaning, category = definition
                metric_registry.extend((
                    {"metric": f"{column}::latest", "column": column, "operation": "latest", "category": category, "unit": unit, "meaning": meaning},
                    {"metric": f"{column}::mean_30d", "column": column, "operation": "mean_30d", "category": category, "unit": unit, "meaning": meaning},
                    {"metric": f"{column}::change_30d", "column": column, "operation": "change_30d", "category": category, "unit": unit, "meaning": meaning},
                ))

        return {
            "profiled_start": frame.index[0].date().isoformat() if not frame.empty else None,
            "profiled_end": frame.index[-1].date().isoformat() if not frame.empty else None,
            "row_count": int(len(frame)),
            "columns": catalog,
            "metric_registry": metric_registry,
            "unclassified_columns": [item["name"] for item in catalog if item["category"] == "unclassified"],
        }
