# ADR-013: Share Critic execution and specialize its review criteria

Status: Accepted

## Context

A Critic asked a Glassnode file plan to include Binance volume. It was judging the individual file against the whole report.

## Alternatives

- Apply one checklist everywhere.
- Give each stage a review flavour and acceptance threshold.

## Decision

Keep general Critic instructions and adapter shared. Each module owns its flavours. Each caller selects the flavour and minimum overall rating. Reviewed calls validate the candidate, then request review and pass corrections into retries, up to five attempts.

## Consequences

- An evidence-request turn can pass before measurements exist.
- Retries consume tokens. Deterministic citation errors must be corrected before model review.
