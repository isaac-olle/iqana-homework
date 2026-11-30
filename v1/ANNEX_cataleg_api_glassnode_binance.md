# Catàleg complet de mètriques

> Fonts llegides: [Glassnode – Metric Catalog](https://docs.glassnode.com/data/metric-catalog), [Glassnode – Basic API](https://docs.glassnode.com/basic-api/api) i [Binance USDS-M Futures – Market Data REST API](https://developers.binance.com/docs/derivatives/usds-margined-futures/market-data/REST-API).
> **Què és verificat i què no:** els noms, actius i resolucions de Glassnode i els endpoints de Binance vénen de la documentació. Els **camins exactes de l'API de Glassnode** no figuren al catàleg (només hi ha l'àncora de documentació); s'obtenen amb l'endpoint de *metadata*. Només `indicators/sopr` està confirmat com a exemple. Els punts no verificats estan marcats amb **[?]**.
> **Estat de revisió:** document de treball. Cal creuar-lo amb els fitxers de dades reals i amb el pla d'accés de Glassnode.

---

## 0. Avisos que condicionen el disseny

1. **Pla de Glassnode.** L'API completa és per a subscriptors *Professional*. Els *Advanced* tenen una "Light API": **només 14 dies d'historial, només resolució diària (`1d`), 50 crides al dia i sense endpoints en bloc**. Això limita molt percentils, finestres de 90d i qualsevol comparació històrica. **Cal confirmar quin accés es té** abans de dissenyar finestres.
2. **Binance: els endpoints d'estadístiques tenen historial curt.** Long/short ratio global, taker buy/sell i basis: **només els últims 30 dies**. Open interest històric: **només l'últim mes**. Per a percentils llargs d'aquestes mètriques cal haver guardat les dades en fitxers o acumular-les.
3. **Liquidacions de Binance:** no hi ha cap endpoint públic d'històric al Market Data. L'únic de força-ordres és per a les teves ordres (USER_DATA). Probablement només existeixen via *websocket*; **[?] no verificat**. Cal tractar-les com a no disponibles si no són als fitxers.
4. **Fonts i alias.** Glassnode també ofereix derivats (funding, open interest, volum de futurs), però agregats. L'enunciat demana dades de futurs de Binance, així que s'usa Binance com a font principal i Glassnode com a contrast.
5. **Correccions respecte a esborranys anteriors:** a la llista de Glassnode que he llegit no apareix "Exchange Net Position Change" ni "Exchange Inflow Volume (Total)". Hi ha *Exchange Balance (Total/Percent)*, *Exchange Outflow Volume (Mean/Total)*, *Exchange Inflow Volume (Mean)* i *Exchange Withdrawals*. El flux net s'ha de derivar del balanç d'exchanges.

**Abreviatures d'actius i resolucions (Glassnode)**
- **A** = BNB, BTC, DOGE, ETH, SOL, TON, TRX, USDC, USDT, XRP, ERC-20, SPL-tokens
- **F** = resolucions `1month`, `1w`, `24h`, `1h`, `10m`
- **T** = `24h`, `1h`, `10m`
- **H** = `24h`, `1h`
- **D** = `24h`
- Altres combinacions, escrites explícitament.

---

## 1. Glassnode

Format de cada fila: **Mètrica** · actius · resolucions. (Els camins d'API es treuen de l'endpoint de metadata.)
**Prioritat per al primer catàleg:** ★ = proposada per al nucli.

### 1.1 Market (valoració, preu, volatilitat)
- **Price** · A · F ★
- **Market Cap** · A · F
- **Price Drawdown from ATH** · A · F ★
- **Realized Volatility** (1 setmana, 2 setmanes, 1 mes, 3 mesos, 6 mesos, 1 any, All) · A · T ★ (1 mes i 3 mesos)
- **MVRV Ratio** · A · T ★
- **MVRV Z-Score** · A · T
- **LTH-MVRV** · BTC · H
- **STH-MVRV** · BTC · H
- **Realized Cap** · A · T
- **Realized Price** · A · T
- **Delta Cap** · BTC · F
- **HODL Cave** · A · `1w`

### 1.2 Derivatives (agregat Glassnode)
- **Futures Perpetual Funding Rate** · A · T
- **Futures Perpetual Funding Rate V2** · A · T
- **Futures Open Interest** · A · T
- **Futures Open Interest (Current)** · A · `10m`
- **Futures Volume 24h** · A · T
- **Futures Volume 24h (Latest)** · A · `10m`

### 1.3 Institutions (ETFs)
- **Purpose Bitcoin ETF AUM / Flows / Holdings** · BTC · D
- **US Spot ETF Balances** · BTC, DOGE, ETH, SOL, XRP, ERC-20 · `1month`, `1w`, `24h`
- **US Spot ETF Balances (Latest 24h)** · idem · `24h`
- **US Spot ETF Flows** · idem · `1month`, `1w`, `24h`
- **US Spot ETF Net Flows** · idem · `1month`, `1w`, `24h`

### 1.4 Treasuries
- **Treasury Balances (Companies)** · BNB, BTC, DOGE, ETH, SOL, TON, TRX, XRP, ERC-20, SPL-tokens · D
- **Treasury Balances (Governments)** · BTC · D

### 1.5 Supply
- **Circulating Supply** · A · F
- **Adjusted Supply** · BTC · T
- **Inflation Rate** · BTC, ETH · H
- **Issuance** · BTC, ETH · T
- **Minted Supply**, **Burned Supply** · ETH · F
- **Burn Rate (Base Fee)**, **Tips (Priority Fee)** · ETH · F
- **Probably Lost Supply**, **Provably Lost Supply** · BTC · D
- **Long-Term Holder Supply** · BTC · D ★
- **Short-Term Holder Supply** · BTC · D
- **Long-Term Holder Position Change** · BTC · D ★
- **Percent Supply in Profit** · A · H ★
- **Supply in Profit**, **Supply in Loss** · A · H
- **Supply by TxOut Type** · BTC · D
- **HODL Waves**, **Realized Cap HODL Waves** · A · T
- **Supply Last Active:** `<24h`, `1d-1w`, `1w-1m`, `1m-3m`, `3m-6m`, `6m-12m`, `1y-2y`, `2y-3y`, `3y-5y`, `5y-7y`, `7y-10y`, `>10y`, `1+ anys`, `2+ anys` (BTC), `3+ anys` (BTC), `5+ anys` (BTC) · majoritàriament A · T

### 1.6 Addresses
- **Active Addresses** · A · F ★
- **Active Addresses (with contracts)** · ETH · F
- **Receiving Addresses**, **Sending Addresses** · A · F
- **New Addresses**, **Total Addresses** · A · F
- **Addresses with Non-Zero Balance** · A · T
- **Addresses with Balance ≥** 0.01, 0.1, 1, 10, 100, 1k, 10k (unitats de l'actiu) · A · T; **≥ 32 ETH** · ETH · T
- **Addresses with Balance ≥ $** 1, 10, 100, 1k, 10k, 100k, 1M · BTC, ETH · D
- **Address Supply Distribution** · A · T
- **Addresses in Profit**, **Percent Addresses in Profit** · A · H
- **Activity Retention Rate**, **Holder Accumulation Ratio**, **Holder Retention Rate** · BTC, ETH, USDC, USDT, ERC-20, SPL-tokens · D

### 1.7 Distribution i entitats
- **Exchange Balance (Percent)** · A · T ★
- **Exchange Balance (Total)** · A · T ★
- **Miner Balance**, **Miner Net Position Change** · BTC · T
- **Supply in Smart Contracts** · ETH, USDC, USDT, ERC-20, SPL-tokens · D
- **Gini Coefficient**, **Herfindahl Index**, **Supply of Top 1% Addresses** · BNB, DOGE, ETH, SOL, TON, TRX, USDC, USDT, XRP, ERC-20, SPL-tokens · D
- **Saldos de grans titulars:** Bhutan Government, El Salvador Government, German Government, US Government, Luna Foundation Guard, Mt. Gox, WBTC, Donald Trump (ETH) · T
- **Entities Supply Distribution** · BTC · T
- **Number of Whales** · BTC · T ★

### 1.8 Transactions
- **Transaction Count**, **Transaction Rate** · BNB, BTC, DOGE, ETH, SOL, TON, TRX, XRP · F
- **Transfer Count**, **Transfer Rate** · A · F
- **Transaction Size (Mean/Total)** · BTC · F
- **Exchange Inflow Volume (Mean)** · BTC, ETH, USDC, USDT, ERC-20, SPL-tokens · T
- **Exchange Outflow Volume (Mean/Total)** · idem · T ★
- **Exchange Withdrawals** · idem · T
- **Contract Calls (External/Internal)** · ETH · H
- **NFTs Transactions (Absolute/Relative)** · ETH · D
- **Transaction Type Breakdown (Absolute/Relative)** · ETH · D
- **SegWit Adoption**, **Taproot Adoption**, **Spent Output Types** · BTC · D

### 1.9 Fees
- **Fees (Mean/Median/Total)** · BNB, BTC, DOGE, ETH, SOL, TON, TRX, XRP · F
- **Fee Ratio Multiple (FRM)** · BTC, ETH · T
- **Gas Price (Mean/Median)**, **Gas Used (Mean/Median/Total)** · ETH, USDC, USDT, ERC-20, SPL-tokens · F
- **Transaction Gas Limit (Mean/Median)** · ETH · F
- **Gas Usage by NFTs / by Transaction Type (Absolute/Relative)** · ETH · D

### 1.10 Mining
- **Hash Rate**, **Difficulty** · BTC, ETH · F
- **Miner Revenue (Block Rewards)** · BTC · T
- **Miner Revenue (Fees/Total)** · BTC, ETH · T
- **Thermocap**, **Market Cap to Thermocap Ratio** · BTC, ETH · H

### 1.11 Blockchain
- **Block Height**, **Block Interval (Mean/Median)**, **Block Size (Mean/Total)**, **Blocks Mined** · BTC, ETH · F
- **UTXOs (Total/Created/Spent)** · BTC · F
- **UTXO Value Created / Spent (Mean/Median/Total)** · BTC · F
- **UTXOs in Profit**, **UTXOs in Loss**, **Percent UTXOs in Profit** · BTC · H

### 1.12 Indicators (cicle, rendibilitat, comportament)
**Valoració i cicle**
- **Net Unrealized Profit/Loss (NUPL)** · A · H ★
- **LTH-NUPL**, **STH-NUPL** · A · H
- **Relative Unrealized Profit / Loss** · A · H
- **Investor Capitalization** · BTC, ETH · H
- **RHODL Ratio** · BTC · H
- **Puell Multiple** · BTC · D
- **Reserve Risk** · BTC · H
- **CVDD**, **Balanced Price** · BTC · D
- **Pi Cycle Top Indicator** · BTC, ETH · D
- **Power-Law Model** · BTC · D
- **Stock-to-Flow Ratio**, **Stock-to-Flow Deflection** · BTC · D / H
- **Seller Exhaustion Constant** · BTC, ETH · D
- **Fear & Greed Index** · BTC · D ★
- **Cost Basis Distribution Heatmap**, **URPD (ATH-Partitioned)** · BTC, ETH, etc. · D

**Rendibilitat realitzada**
- **SOPR** · A · H ★
- **aSOPR** · BTC · T
- **Net Realized Profit/Loss**, **Realized Profit**, **Realized Loss**, **Realized P/L Ratio** · A · H
- **Realized Profits-to-Value (RPV) Ratio** · BTC · H
- **ASOL**, **MSOL** · A · H

**Comportament dels tenidors i edat de les monedes**
- **Accumulation Trend Score** · BTC · D ★
- **Hodler Net Position Change** · A · T
- **Hodled or Lost Coins** · A · T
- **Liveliness** · A · T
- **Dormancy**, **Dormancy Flow**, **Supply-Adjusted Dormancy** · A/BTC · H/D/T
- **Coin Days Destroyed (CDD)**, **Binary CDD**, **Supply-Adjusted CDD**, **90D CDD**, **Coin Years Destroyed (CYD)**, **Supply-Adjusted CYD**, **Coin Blocks Created/Destroyed** · BTC (CDD en A) · T/D/H
- **Spent Outputs** i **Spent Volume** per franja d'edat (`<1h`, `1h-24h`, `1d-1w`, `1w-1m`, `1m-3m`, `3m-6m`, `6m-12m`, `1y-2y`, `2y-3y`, `3y-5y`, `5y-7y`, `7y-10y`, `>10y`), **Spent Output Age Bands**, **Spent Volume Age Bands (SVAB)** · BTC · T

**Relació i xarxa**
- **NVT Ratio**, **NVT Signal**, **Velocity** · A · T
- **Stablecoin Supply Ratio (SSR)** i **SSR Oscillator** · BTC · H
- **Difficulty Ribbon**, **Difficulty Ribbon Compression** · BTC · D; **Hash Ribbon** · BTC · H

### 1.13 Altres categories
- **Ethereum 2.0 / staking:** Epoch Height, Slot Height, Missed Blocks, Orphaned Blocks, Attestation Count, Slashing Event Count, Voluntary Exit Count, ETH 2.0 New Deposits, New Value Staked, Total Number of Deposits, **Total Value Staked** (i per proveïdor), Stake Effectiveness, Staking Deposits, Total Effective Balance, Estimated Annual Issuance (i ROI per validador), Active Validators, Average Validator Balance, New Validators, Total Number of Validators, Participation Rate · ETH
- **Bridges:** Deposits By Chain, Net Flow By Chain, TVL, TVL Relative, Withdrawals By Chain · ETH · D
- **DeFi:** Total Value Locked in DeFi (TVL) · ETH · D
- **Lightning Network** (BTC): Capacity, Gini Capacity Distribution, Channel Size (Mean/Median), Gini Channel Distribution, Number of Channels, Base Fee (Median), Fee Rate (Median), Node Connectivity, Number of Nodes
- **Mempool** (BTC): Total Amount of Fees (i per tarifa relativa), Transaction Count (i per tarifa relativa), Transactions Size (i per tarifa relativa)

---

## 2. Binance USDS-M Futures (REST públic)

Base: `https://fapi.binance.com`. Dades en ordre ascendent, marques de temps en mil·lisegons. Tipus d'accés: públic, excepte on s'indica *clau API (MARKET_DATA)*.

### 2.1 Candles
| Endpoint | Camí | Notes |
|---|---|---|
| Klines | `/fapi/v1/klines` | `symbol`, `interval`, `limit` ≤ 1500. 12 camps: OHLC, volum, volum en quote, nombre de trades, **volum de taker-buy** (base i quote). |
| Continuous Contract Klines | `/fapi/v1/continuousKlines` | `pair`, `contractType` (PERPETUAL, CURRENT_QUARTER, NEXT_QUARTER, TRADIFI_PERPETUAL) |
| Index Price Klines | `/fapi/v1/indexPriceKlines` | `pair` |
| Mark Price Klines | `/fapi/v1/markPriceKlines` | `symbol` |
| Premium Index Klines | `/fapi/v1/premiumIndexKlines` | `symbol` |

Sense límit d'historial declarat. Pes segons `limit`: 1-99 → 1, 100-499 → 2, 500-1000 → 5, >1000 → 10.

### 2.2 Funding i preus de referència
| Endpoint | Camí | Notes |
|---|---|---|
| Mark Price + funding actual | `/fapi/v1/premiumIndex` | markPrice, indexPrice, estimatedSettlePrice, lastFundingRate, interestRate, nextFundingTime. **Instantània, no historial.** |
| Funding Rate History | `/fapi/v1/fundingRate` | `limit` ≤ 1000. fundingRate, fundingTime, markPrice, rateType. Sense límit d'historial declarat. |
| Funding Rate Info | `/fapi/v1/fundingInfo` | Cota/ranura i interval de funding per símbol |

### 2.3 Open interest i posicionament
| Endpoint | Camí | Historial | Notes |
|---|---|---|---|
| Open Interest (actual) | `/fapi/v1/openInterest` | instantània | |
| **Open Interest Statistics** | `/futures/data/openInterestHist` | **1 mes** | `period` 5m…12h+, `limit` ≤ 500. sumOpenInterest, sumOpenInterestValue |
| **Global Long/Short Account Ratio** | `/futures/data/globalLongShortAccountRatio` | **30 dies** | longShortRatio, longAccount, shortAccount |
| **Top Trader Long/Short Account Ratio** | `/futures/data/topLongShortAccountRatio` | **[?]** | Requereix clau API. Detalls no verificats. |
| **Top Trader Long/Short Position Ratio** | `/futures/data/topLongShortPositionRatio` | **[?]** | Camí i detalls no verificats. |
| **Taker Buy/Sell Volume** | `/futures/data/takerlongshortRatio` | **30 dies** | buySellRatio, buyVol, sellVol |
| **Basis** | `/futures/data/basis` | **30 dies** | `pair`, `contractType`. basisRate, annualizedBasisRate, basis |
| Quarterly Settlement Price | `/futures/data/delivery-price` | | deliveryTime, deliveryPrice |

### 2.4 Mercat en viu
| Endpoint | Camí | Notes |
|---|---|---|
| 24hr Ticker | `/fapi/v1/ticker/24hr` | variació, volum, quoteVolume, nombre de trades |
| Symbol Price Ticker (v1 deprecat / v2) | `/fapi/v1/ticker/price`, `/fapi/v2/ticker/price` | |
| Book Ticker | `/fapi/v1/ticker/bookTicker` | millor bid/ask |
| Order Book | `/fapi/v1/depth` | `limit` 5…1000 (instantània) |
| RPI Order Book | `/fapi/v1/rpiDepth` | |
| Recent Trades | `/fapi/v1/trades` | |
| Old Trades Lookup | `/fapi/v1/historicalTrades` | clau API; **1 mes** |
| Aggregate Trades | `/fapi/v1/aggTrades` | **48 hores**; finestres < 1 h si es passen start i end |

### 2.5 Metadades i risc
- Exchange Information `/fapi/v1/exchangeInfo` (rate limits, filtres, contractes)
- Server Time `/fapi/v1/time`, Ping `/fapi/v1/ping`
- Composite Index Info `/fapi/v1/indexInfo`, Index Constituents `/fapi/v1/constituents`
- Multi-Assets Asset Index `/fapi/v1/assetIndex`
- Insurance Fund Balance `/fapi/v1/insuranceBalance`
- ADL Risk `/fapi/v1/symbolAdlRisk` (actualitzat cada 30 min)
- Trading Schedule **[?]**

### 2.6 Liquidacions
No hi ha endpoint públic d'històric al Market Data (vegeu avís 3). Si no són als fitxers, es degrada a "no disponible".

---

## 3. Mètriques derivades per codi (candles i sèries)

Totes **calculades pel codi** a partir de candles o de les sèries anteriors. No necessiten font externa.

**Preu i tendència:** retorns (1d, 7d, 30d, 90d), distància a mitjanes mòbils (20/50/100/200d), **Mayer Multiple** (preu / MM200), pendent de tendència, creuaments de mitjanes (golden/death cross), posició dins del rang N dies, màxims i mínims recents, drawdown, durada del drawdown.

**Volatilitat i rang:** volatilitat realitzada (diverses finestres), ATR, rang mitjà diari, volatilitat de Parkinson/Garman-Klass, ràtio volatilitat curta/llarga.

**Volum i flux:** z-score del volum, volum relatiu, desequilibri de taker (a partir de volum de taker-buy de les candles), VWAP.

**Impuls:** RSI, MACD, rate of change, estocàstic.

**Derivats calculats:** variació de l'open interest (1d, 7d), OI/volum, OI / market cap, funding acumulat (suma sobre N períodes), z-score del funding, divergència preu-OI, basis anualitzat, correlació funding-preu.

**Estadístiques transversals:** percentil històric i z-score de **qualsevol** mètrica en cada finestra, canvi % i canvi absolut, acceleració, autocorrelació, correlació entre mètriques, matriu de correlacions (per detectar redundància).

---

## 4. Subconjunt nucli recomanat per al primer catàleg

> Aquesta és la selecció que cal discutir. No és una afirmació que "són les millors"; són les més defensables i verificables amb el que s'ha llegit.

**On-chain (Glassnode):** MVRV Ratio, NUPL, SOPR, Percent Supply in Profit, LTH Supply, LTH Position Change, Exchange Balance (Percent), Exchange Outflow Volume (Total), Active Addresses, Number of Whales, Accumulation Trend Score, Fear & Greed Index, Price Drawdown from ATH, Realized Volatility.

**Derivats (Binance):** funding rate (històric), open interest (històric, 1 mes), global long/short ratio, taker buy/sell, basis.

**Derivades per codi:** retorns multi-finestra, volatilitat realitzada, z-score del volum, distància a MM200, variació d'OI, funding acumulat.

**Segons l'accés que tingui el pla de Glassnode i els fitxers**, aquest conjunt es reduirà. Per exemple, amb la Light API (14 dies, diari) només tindrà sentit una part dels indicadors i les finestres seran curtes.

**Redundàncies a vigilar** (compten la mateixa informació): MVRV ↔ NUPL ↔ Realized Price ↔ MVRV Z-Score; SOPR ↔ NUPL ↔ Realized P/L; funding ↔ basis ↔ long/short; open interest ↔ liquidacions; volatilitat ↔ ATR.

---

## 5. Camps que cada mètrica ha de tenir al registre

Perquè la puntuació i el planner funcionin, cada entrada del registre (`config/metrics.yaml`) ha de portar:

```yaml
nom: mvrv_ratio
font: glassnode            # glassnode | binance | derived
endpoint: "..."            # camí obtingut de metadata (Glassnode) o de la doc (Binance)
actius: [BTC]
resolucio: 24h
historial_minim_dies: 90   # mínim perquè el percentil tingui sentit
normalitzacio: percentile_90d
alta_vol_dir: risc         # risc | oportunitat | neutre
descripcio: "..."          # el que veu el planner
dependencies: []           # si és derivada d'altres mètriques
supòsits: "..."
disponible: true           # false si no és als fitxers o no es té accés
```
