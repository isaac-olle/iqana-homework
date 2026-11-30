# ADR-002: Start with a file and a market action

Status: Superseded by ADR-004

## Context

The brief gave us agent names before we had defined what the user would submit or receive. Forecasting Bitcoin from futures data gave those roles a concrete task.

## Alternatives

- Start with one dataset and a market scenario.
- Start with a research question and discover its sources.

## Decision

Use one CSV per V1 run and explore a possible market action as the intended outcome.

## Consequences

- A single futures series made the first workflow tractable.
- Requests about other assets or indicators exposed assumptions specific to the Bitcoin example.
