# ADR-004: Generate an analytical report from a written request

Status: Accepted

## Context

A futures file alone gives insufficient context for an entry or exit decision. We wanted to explain behaviour across indicators and let users specify the asset, dates and interests.

## Alternatives

- Require a trading action for every dataset.
- Maintain a conversation across turns.
- Accept one independent report request.

## Decision

Validate the request in Text and generate the report ID there. Launch CreateReport through a port. Use the ID to associate inputs with the report. Defer a persistent input relationship table. Provide conditional scenarios when requested.

## Consequences

- Other input types can later initiate a report.
- The prototype does not retain a conversation history.
