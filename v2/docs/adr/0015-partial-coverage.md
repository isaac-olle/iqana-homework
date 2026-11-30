# ADR-015: Analyze available periods and disclose gaps

Status: Accepted

## Context

Glassnode ends on 11 November 2025 while Binance can cover the rest of that year. Missing OTC or spot measures also have different implications from a failed analysis.

## Alternatives

- Abort when a requested source is incomplete.
- Use available observations with explicit coverage.

## Decision

Track coverage per column. Continue analyzing available sources, align periods for comparisons and consolidate repeated limitations. Keep absent series, uncovered dates and incomplete analyses distinguishable.

## Consequences

- A report can still describe December futures activity.
- Annual sums with unequal coverage require qualification.
