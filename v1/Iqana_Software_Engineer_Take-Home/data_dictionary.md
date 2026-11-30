# Data dictionary

The challenge ships three CSV files: daily Bitcoin metrics from Glassnode, and hourly close prices and hourly volumes for Binance futures. This document describes every file and field.

## General conventions

| Item | Convention |
|---|---|
| Format | CSV, comma-separated, UTF-8, header row, no quoting, CRLF line endings |
| Time zone | All timestamps are UTC |
| Missing values | An empty cell means there is no value for that field at that timestamp |
| Decimal separator | `.` |

## Files

| File | Content | Resolution | Columns |
|---|---|---|---|
| `btc_glassnode_metrics.csv` | Bitcoin on-chain, market and derivatives metrics | 1 day | `timestamp` + 79 metrics |
| `binance_futures_close_price_1h_rest_20260116_1234.csv` | Close price per contract | 1 hour | `Timestamp` + 81 contracts |
| `binance_futures_quote_asset_volume_price_1h_rest_20260116_1234.csv` | Traded volume per contract, in quote currency | 1 hour | `Timestamp` + 81 contracts |

## Binance futures files

Both Binance files have the same layout: one row per hour, one column per contract. The contracts are Binance USDⓈ-M perpetual futures quoted in USDT, obtained from Binance's public REST API (klines).

| Column | Type | Unit | Description |
|---|---|---|---|
| `Timestamp` | datetime, `YYYY-MM-DD HH:MM:SS` | UTC | Open time of the 1-hour candle. The row `2025-01-01 13:00:00` covers 13:00:00 to 13:59:59 |
| `<SYMBOL>` in the close-price file | float | USDT | Last traded price of the candle (close) |
| `<SYMBOL>` in the volume file | float | USDT | Quote asset volume: total notional traded during the candle, in USDT |

**Contracts (81):** AAVEUSDT, ADAUSDT, ALGOUSDT, APEUSDT, APTUSDT, ARBUSDT, ARKUSDT, ATOMUSDT, AVAXUSDT, AXSUSDT, BATUSDT, BCHUSDT, BNBUSDT, BSVUSDT, BTCUSDT, BTSUSDT, CAKEUSDT, COMPUSDT, DASHUSDT, DGBUSDT, DOGEUSDT, DOTUSDT, EGLDUSDT, EOSUSDT, ETCUSDT, ETHUSDT, FILUSDT, FLOWUSDT, FTMUSDT, GASUSDT, HBARUSDT, ICPUSDT, ICXUSDT, IMXUSDT, INJUSDT, IOTAUSDT, KASUSDT, KLAYUSDT, KNCUSDT, KSMUSDT, LDOUSDT, LINKUSDT, LSKUSDT, LTCUSDT, MANAUSDT, MATICUSDT, MKRUSDT, NEARUSDT, NEOUSDT, OMGUSDT, ONTUSDT, OPUSDT, POLUSDT, QNTUSDT, QTUMUSDT, RNDRUSDT, RVNUSDT, SANDUSDT, SCUSDT, SOLUSDT, STEEMUSDT, STXUSDT, SUIUSDT, SYSUSDT, TAOUSDT, THETAUSDT, TONUSDT, TRXUSDT, UNIUSDT, VETUSDT, WAVESUSDT, XEMUSDT, XLMUSDT, XMRUSDT, XRPUSDT, XTZUSDT, XVGUSDT, YFIUSDT, ZECUSDT, ZILUSDT, ZRXUSDT.

## Glassnode file

One row per day. Most metrics come from Glassnode; the Fear & Greed Index is a third-party sentiment index included in the same file. Metric definitions follow [Glassnode's documentation](https://docs.glassnode.com/).

| Column | Type | Unit | Description |
|---|---|---|---|
| `timestamp` | datetime, `M/D/YY H:MM` | UTC | The day the row refers to, written as 00:00 of that day. Example: `1/3/09 0:00` is 3 January 2009 |

### Price, valuation and profitability

| Column | Unit | Description |
|---|---|---|
| `btc_price` | USD | Bitcoin price |
| `btc_mvrv_z_score` | ratio | MVRV Z-Score: market value minus realized value, divided by the standard deviation of market value |
| `btc_network_value_to_transactions_signal` | ratio | NVT Signal: market cap divided by the 90-day moving average of on-chain transfer volume in USD |
| `btc_adjusted_sopr` | ratio | Adjusted Spent Output Profit Ratio: realized value divided by value at creation of spent outputs, excluding outputs younger than 1 hour |
| `btc_percent_upply_in_profit` | fraction (0–1) | Share of circulating supply whose price at last move is below the current price |
| `btc_puell_multiple` | ratio | Daily issuance value in USD divided by its 365-day moving average |
| `btc_stablecoin_supply_ratio_oscillator` | z-score | Stablecoin Supply Ratio (Bitcoin market cap / stablecoin market cap), expressed as a deviation from its 200-day mean in standard deviations |
| `btc_fear_greed_index` | index (0–100) | Crypto Fear & Greed Index: 0 = extreme fear, 100 = extreme greed |

### Coin days destroyed and long-term holder metrics

| Column | Unit | Description |
|---|---|---|
| `btc_supply_adjusted_cdd` | ratio | Coin Days Destroyed divided by circulating supply |
| `vocdd` | USD | Value of Coin Days Destroyed: CDD weighted by price |
| `mvocdd` | USD | Median Value of Coin Days Destroyed |
| `hodl_bank` | USD | HODL Bank: cumulative opportunity cost of holding rather than selling |
| `reserve_risk` | ratio | Price divided by HODL Bank |

### Supply by wallet size

Bitcoin held by addresses whose balance falls in a range. Unit: BTC. Range bounds in the names: `0001` = 0.001, `001` = 0.01, `01` = 0.1, `1k` = 1,000, `10k` = 10,000, `100k` = 100,000.

| Column | Balance range (BTC) |
|---|---|
| `supply_by_wallet_size_0001_001` | 0.001 – 0.01 |
| `supply_by_wallet_size_001_01` | 0.01 – 0.1 |
| `supply_by_wallet_size_01_1` | 0.1 – 1 |
| `supply_by_wallet_size_1_10` | 1 – 10 |
| `supply_by_wallet_size_10_100` | 10 – 100 |
| `supply_by_wallet_size_100_1k` | 100 – 1,000 |
| `supply_by_wallet_size_1k_10k` | 1,000 – 10,000 |
| `supply_by_wallet_size_10k_100k` | 10,000 – 100,000 |
| `supply_by_wallet_size_above_100k` | more than 100,000 |
| `supply_by_wallet_size_aggregated` | all addresses, including those holding less than 0.001 |

### HODL waves

Share of circulating supply grouped by the time since the coins last moved. Unit: fraction (0–1).

| Column | Age band |
|---|---|
| `btc_hodl_waves_24h` | less than 24 hours |
| `btc_hodl_waves_1d_1w` | 1 day – 1 week |
| `btc_hodl_waves_1w_1m` | 1 week – 1 month |
| `btc_hodl_waves_1m_3m` | 1 – 3 months |
| `btc_hodl_waves_3m_6m` | 3 – 6 months |
| `btc_hodl_waves_6m_12m` | 6 – 12 months |
| `btc_hodl_waves_1y_2y` | 1 – 2 years |
| `btc_hodl_waves_2y_3y` | 2 – 3 years |
| `btc_hodl_waves_3y_5y` | 3 – 5 years |
| `btc_hodl_waves_5y_7y` | 5 – 7 years |
| `btc_hodl_waves_7y_10y` | 7 – 10 years |
| `btc_hodl_waves_more_10y` | more than 10 years |

### Realized profit

| Column | Unit | Description |
|---|---|---|
| `btc_realized_profit_by_lth/sth_subset_aggregated` | USD | Realized profit of all coins spent that day |
| `btc_realized_profit_by_lth/sth_subset_lth` | USD | Realized profit from long-term holders (coins held 155 days or more) |
| `btc_realized_profit_by_lth/sth_subset_sth` | USD | Realized profit from short-term holders (coins held less than 155 days) |

### Market cap by profit and loss

Market cap, in USD, of the coins whose unrealized profit or loss falls in a range. The range is in percent relative to the price at which the coins last moved; `less_-78.6` and `more_300` are open-ended.

| Column | Unrealized P/L range (%) |
|---|---|
| `market_cap_by_profit_and_loss_less_-78.6_pct` | below −78.6 |
| `market_cap_by_profit_and_loss_-78.6_-61.8_pct` | −78.6 to −61.8 |
| `market_cap_by_profit_and_loss_-61.8_-38.2_pct` | −61.8 to −38.2 |
| `market_cap_by_profit_and_loss_-38.2_-23.6_pct` | −38.2 to −23.6 |
| `market_cap_by_profit_and_loss_-23.6_-10.0_pct` | −23.6 to −10.0 |
| `market_cap_by_profit_and_loss_-10.0_0_pct` | −10.0 to 0 |
| `market_cap_by_profit_and_loss_0_20_pct` | 0 to 20 |
| `market_cap_by_profit_and_loss_20_40_pct` | 20 to 40 |
| `market_cap_by_profit_and_loss_40_60_pct` | 40 to 60 |
| `market_cap_by_profit_and_loss_60_100_pct` | 60 to 100 |
| `market_cap_by_profit_and_loss_100_300_pct` | 100 to 300 |
| `market_cap_by_profit_and_loss_more_300_pct` | above 300 |
| `market_cap_by_profit_and_loss_aggregated` | all ranges |

### US spot Bitcoin ETFs

| Column | Unit | Description |
|---|---|---|
| `btc_us_spot_etf_net_flows` | BTC | Net daily flow into US spot Bitcoin ETFs |
| `btc_us_spot_etf_total` | BTC | Total net daily flow across US spot Bitcoin ETFs |
| `btc_us_spot_etf_ARKB` | BTC | Net daily flow, ARK 21Shares Bitcoin ETF |
| `btc_us_spot_etf_BITB` | BTC | Net daily flow, Bitwise Bitcoin ETF |
| `btc_us_spot_etf_BRRR` | BTC | Net daily flow, Valkyrie / CoinShares Bitcoin Fund |
| `btc_us_spot_etf_BTCO` | BTC | Net daily flow, Invesco Galaxy Bitcoin ETF |
| `btc_us_spot_etf_BTCW` | BTC | Net daily flow, WisdomTree Bitcoin Fund |
| `btc_us_spot_etf_FBTC` | BTC | Net daily flow, Fidelity Wise Origin Bitcoin Fund |
| `btc_us_spot_etf_GBTC` | BTC | Net daily flow, Grayscale Bitcoin Trust |
| `btc_us_spot_etf_IBIT` | BTC | Net daily flow, iShares Bitcoin Trust (BlackRock) |
| `btc_estimated_wisdomtree_bitcoin_etf_balance` | BTC | Estimated BTC held by WisdomTree |
| `btc_estimated_blackrock_bitcoin_etf_balance` | BTC | Estimated BTC held by BlackRock |
| `btc_estimated_grayscale_bitcoin_etf_balance` | BTC | Estimated BTC held by Grayscale |
| `btc_estimated_bitwise_etf_balances` | BTC | Estimated BTC held by Bitwise |

Positive flows are inflows; negative flows are outflows.

### Derivatives

| Column | Unit | Description |
|---|---|---|
| `btc_futures_open_interest_crypto_margin_perpetual` | BTC | Open interest of perpetual futures margined in BTC (coin-margined) |
| `btc_futures_open_interest_crypto_margin_relative_perpetual` | fraction (0–1) | Coin-margined perpetual open interest as a share of total perpetual open interest |
| `btc_futures_perpetual_funding_rate_<exchange>` | decimal rate | Average perpetual funding rate on that exchange for the day, per funding interval (usually 8 hours). 0.0001 = 0.01 %. Positive: longs pay shorts |
| `btc_futures_perpetual_funding_rate_mean` | decimal rate | Average funding rate across exchanges |
| `btc_futures_perpetual_funding_rate_all` | decimal rate | Funding rate across all covered exchanges |

Exchanges with a funding-rate column: `binance`, `bitfinex`, `bitmex`, `bybit`, `deribit`, `ftx`, `huobi`, `kraken`, `okex`.

### Exchange and entity flows

| Column | Unit | Description |
|---|---|---|
| `btc_total_transfer_volume_to_otc_desk_wallets` | BTC | Daily on-chain volume sent to wallets attributed to OTC desks |
