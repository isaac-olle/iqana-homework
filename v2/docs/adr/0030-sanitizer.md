# 0030 — Sanitize each file when it enters the system

Status: Proposed

## Context

The CSV checks in `step/infrastructure/csv_library.py` find data that is malformed: invalid timestamps,
duplicate timestamps (identical or conflicting), missing timestamps, non-numeric and infinite values,
non-positive prices and negative volumes ([ADR-017](0017-csv-quality.md)). On the challenge files they only
report duplicates: 3 identical timestamps in the Binance close file, 2 conflicting ones in the volume file
(72–76 pairs differ by about 33 %) and 1 identical one in Glassnode.

A manual audit of the three files on 2026-12-02 found problems in data that is well formed and therefore
passes every check. The scripts were pandas profiles run outside the service; the numbers below are from
that run.

| Problem | File | Evidence | What the system does today |
|---|---|---|---|
| Delisted pairs with the last price carried forward | Binance close and volume | 9 pairs keep one price with zero volume until the end of the file: SCUSDT for 31,421 h from 2022-06-17, DGB 15,724 h, BTS 15,576 h, WAVES 14,021 h, KLAY 10,829 h, XEM 9,676 h, FTM 9,004 h, OMG 8,405 h, MKR 3,125 h | Counts them as valid closes and as valid zero-volume days, so coverage runs to 2026-01-16 and a report can call a dead market "stable" |
| Ticker migrations | Binance | MATICUSDT is frozen 170 h before it ends and POLUSDT starts 2024-09-13; RNDRUSDT is frozen 335 h and has no successor in the file | The frozen weeks are treated as real; MATIC and POL are unrelated series |
| Zero volume while the price moves | Binance volume | APTUSDT, 2025-04-26 to 2025-05-02, 168 h | Seven daily volumes of 0 instead of a gap |
| Zeros before a series exists | Glassnode | `btc_mvrv_z_score` (371 days), `btc_percent_upply_in_profit` (561), realized profit (466), all before BTC has a price (2010-07-18); futures open interest (96 days, 2019-10-29 to 2020-02-01) | The zeros enter means, ranges and changes |
| Zeros on non-trading days | Glassnode | US spot ETF flows are 0 on all 190 weekend days and never non-zero on a weekend | Means and sums over calendar days are diluted |
| Suspicious constant zeros | Glassnode | `btc_futures_perpetual_funding_rate_bitfinex` is exactly 0 on 915 days, in runs of up to 49 days | Not verified: could be real or filled gaps |
| Total that is not the sum of its parts | Glassnode | `btc_us_spot_etf_total` differs from the sum of the eight listed funds on 362 days | Probably funds without a column; a caveat for the dictionary, not corruption |

The audit also confirmed what is real and must not be removed: the 2021-05-19 12:00 candle (−35 to −50 % in
many pairs at once), VOCDD spikes such as 2024-05-28 (Mt. Gox coins moving), the end of FTX funding in
November 2022, and a difference of up to 2.8 % between Glassnode `btc_price` and the Binance close during
March 2020 (different daily cut-off). Internal sums hold: HODL-wave bands add to 1, profit-and-loss and
wallet-size bands match their aggregates, LTH + STH matches the aggregate.

The line between "corrupt" and "unusual" depends on what the series means, which is in the data dictionary,
not in a fixed threshold. And none of these problems depends on the report: SCUSDT is frozen after
2022-06-17 whatever the request asks.

## Decision

1. **Sanitize a file when it enters the system, once per file version.** A Sanitizer runs as part of file
   ingestion, before the file joins the catalog. Every report then reads data that is already sanitized.
   *Why:* the problems belong to the file, not to a request. Judging them per report would repeat the same
   work, cost and model calls on every run, and two reports could judge the same series differently.
2. **Python detects, the agent judges, Python applies.**
   - Deterministic detectors, next to the CSV checks, return suspect segments per column: frozen values
     with zero volume, zero volume while the price moves, zeros before a series has data, zeros on
     non-trading days, long runs of an identical value, single-step moves far outside the column's
     history, totals that do not match their parts.
   - The Sanitizer agent receives those segments with the data dictionary and a little surrounding data,
     and returns a decision per segment: `exclude`, `keep_with_warning` or `keep`, with a reason (for
     example "delisted on 2022-06-17", "non-trading day", "market-wide crash, real").
   - The decisions are stored with the file version and applied deterministically: excluded segments
     become missing values for the coverage, the Swapper and the Asker. The agent never changes a value,
     and the original file is kept.

   *Why:* the judgement needs meaning (a flat price can be a delisting or a stable asset; a −50 % candle
   can be a bad tick or a crash), and numbers stay deterministic as
   [ADR-001](0001-deterministic-computation.md) requires.
3. **Every decision is recorded and reaches the reports.** The catalog carries the exclusions and their
   reasons as data-quality issues, so the Contexter, the Data Analyzer, the Reporter and the run viewer see
   what was left out and why.
4. **The Critic reviews the Sanitizer** with its own flavour: every `exclude` must cite the detector
   evidence, and nothing the detectors did not flag may be excluded.
   *Why:* an over-eager Sanitizer silently removes the most interesting events.

## Why it is not built now

The brief gives three files that are already in the system; it does not ask for a way to add files. The
Sanitizer belongs to that ingestion feature, so building it would mean building ingestion first, outside
the scope of the challenge. The submitted version documents the known problems in the README instead.

## Alternatives considered

- **A Sanitizer step after the Contexter, per report.** It would only look at the selected files and
  period, but it repeats the same judgement on every run, adds a model call and a Critic review to each
  report, and can give different answers for the same file. Rejected for the reasons in decision 1.
- **Deterministic rules only, in `csv_library.py`.** Cheaper, reproducible and testable, and it would catch
  the frozen tails and placeholder zeros on its own. Rejected as the whole answer because the thresholds
  encode judgements (how long is "frozen", is a weekend a non-trading day for this metric) that the
  dictionary should decide. The detectors in decision 2 are this alternative; the agent is added on top.
- **Let the Data Analyzer handle it.** Rejected: it is already the slowest and most expensive stage
  ([ADR-026](0026-data-analyzer-cost.md)), and each file's analyzer would judge the same series again.
- **Clean the files by hand, outside the system.** Rejected: not traceable, and every new file needs the
  same manual work.

## Consequences

- The cost is paid once per file version, not per report.
- Reports on delisted pairs, APT in April–May 2025, early on-chain history or ETF flows stop using values
  that are not measurements.
- Coverage can shrink: SCUSDT would end on 2022-06-17 instead of 2026-01-16.
- Ingestion needs its own contract (file in, sanitized catalog entry and decisions out) in
  `JSON_CONTRACTS.md`, a prompt and a Critic flavour.
- Results stop being comparable with runs made before the Sanitizer, for the affected series.

## Plan

1. A file ingestion feature: upload or register a file with its dictionary entry, keep the original and
   version it.
2. Detectors that return suspect segments per column, with integration tests against small CSV fixtures
   that reproduce each problem from the audit.
3. The Sanitizer adapter (`MarkdownAdapter` + `ReviewableAdapter`), its prompt and Critic flavour, run by
   the ingestion use case.
4. Store the decisions with the file version; the catalog applies the exclusions to coverage, the Swapper
   and the Asker, and exposes them as data-quality issues.
5. Run the existing three files through ingestion once, so they get the same treatment as new files.
6. A real ingestion of the three files to check the decisions: the delisted tails and APT are excluded, the
   May 2021 crash and the Mt. Gox VOCDD spike are kept.

## Still open

- How the MATIC → POL migration should be presented: two series, or one joined series with the change
  marked.
- Whether the Bitfinex zero runs are real; this needs a second source.
- The detector thresholds (frozen length, move size) need to be measured on the files before they are fixed.
- Whether a file that changes (a new data drop of the same source) is sanitized whole or only for its new
  rows.
