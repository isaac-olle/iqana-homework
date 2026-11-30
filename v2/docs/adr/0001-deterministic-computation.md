# ADR-001: Give measurements a reproducible meaning across agents

Status: Accepted

## Context

What was the highest daily BTCUSDT futures volume in a given year? The source contains hourly candles. Taking the largest hourly value and summing each complete UTC day before taking the maximum both produce plausible numbers in USDT. Only the second answers the question. Moving arithmetic into Python still leaves a design decision about who defines a measurement and how another agent can check what it means.

## Alternatives

- Let each agent define its own calculation, including its aggregation rules.
- Compute a fixed set of statistics for every file and give the same table to every agent.
- Define supported operations and source conventions in code, and let the investigating agent choose the column, operation and window.

## Decision

We chose the third option. The component that selects a measurement changed from the Planner to the Data Analyzer. The calculator retained ownership of what each operation means. For hourly Binance volume it sums 24 valid candles per UTC day. A range over those totals returns the minimum and maximum with their dates.

In V2 the Asker returns measurement rows with their source, column, operation, window and temporal basis. The Analyzer and Mixer cite rows by file, column, operation and window. A movement discovered in a chunk can therefore trigger a calculation over its exact dates before it appears as a quantitative finding.

## Consequences

- Two file investigations requesting the same measurement over the same CSV use the same aggregation and duplicate policy.
- A new quantitative capability, such as a correlation coefficient, requires an explicit calculation with defined alignment and missing-data rules.
- Citation validation checks that the referenced row exists. A finding could still describe a daily maximum as an hourly spike, so the Critic also reviews the interpretation against the row’s temporal basis.
