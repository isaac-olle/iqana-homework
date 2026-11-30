# ADR-006: Give measurement selection to a Planner

Status: Superseded by ADR-009

## Context

Long candle series needed a way to turn local movements into concrete measurement requests. Early iterations also let the Analyzer identify missing metrics.

## Alternatives

- Specify measurements before analysis.
- Let interpretation drive the next measurement.

## Decision

Have the Planner propose measures with operations, columns and windows for deterministic execution. Explore feeding missing measures back to the Planner.

## Consequences

- Measurement plans could be reviewed separately.
- Deciding what to investigate belonged to both Planner and Analyzer, adding a handoff for each follow-up.
