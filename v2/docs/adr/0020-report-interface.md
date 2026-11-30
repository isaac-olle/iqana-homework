# ADR-020: Provide report history and a data explorer

Status: Accepted

## Context

Users need to inspect past reports, compare run cost and duration, and see what data exists for a selected metric.

## Alternatives

- Show only the latest generated report.
- Provide generation, history and interactive source inspection.

## Decision

Use Generate report and Report history tabs. Show a scrollable report and monitoring details. Serve catalog and series through GET endpoints. Cache loaded columns in the browser and constrain dates to column coverage.

## Consequences

- Users can inspect the data behind a report.
- Loading a previously unseen column requires a request.
