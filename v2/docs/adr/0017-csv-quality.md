# ADR-017: Disclose duplicate resolution and measure its effect

Status: Accepted

## Context

Two rows with the same timestamp may disagree. Counting both changes aggregates and choosing one cannot establish its correctness.

## Alternatives

- Discard the source.
- Keep one row under a documented policy and quantify sensitivity.

## Decision

Keep the last row for duplicate timestamps. Flag exact duplicates as informational and conflicting values as errors affecting the measurement. Compare first-row and last-row results for affected calculations. Warn about missing observations.

## Consequences

- Unchanged observations remain usable.
- Policy sensitivity quantifies the difference between two choices. The true value may lie outside them.
