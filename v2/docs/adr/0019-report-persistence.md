# ADR-019: Persist report outcomes and monitoring separately

Status: Accepted

## Context

Users wanted to revisit reports, understand costs and diagnose runs that failed before producing a draft.

## Alternatives

- Keep only local successful outputs.
- Persist report state and append monitoring events.

## Decision

Run local MongoDB with Compose. Use reports for running, completed and failed aggregates with agent_errors, and monitoring for events keyed by run ID. Keep per-file artifacts under the run’s local output directory.

## Consequences

- Failed runs remain visible in history.
- Recovering every artifact requires both the database and local file storage.
