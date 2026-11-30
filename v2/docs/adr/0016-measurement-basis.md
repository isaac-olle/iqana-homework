# ADR-016: Record how each daily measurement was obtained

Status: Accepted

## Context

An hourly file produced a daily extreme without enough information to identify its date or explain which candles contributed.

## Alternatives

- Return a scalar and the source filename.
- Return the measurement window, basis and relevant dates.

## Decision

Aggregate valid Binance volume over 24 hourly candles per UTC day. Use the close of the candle opening at 23:00 UTC for price and native daily Glassnode observations. Return dated extrema and use the last valid close for annual closing comparisons.

## Consequences

- Calculations can be traced to a period and convention.
- A daily volume extreme cannot identify an hourly extreme.
