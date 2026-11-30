# ADR-021: Test numerical rules and the report workflow

Status: Accepted

## Context

Correct calculations alone do not ensure that discoveries reach the Analyzer or that verified evidence reaches the Mixer.

## Alternatives

- Rely on manual report generation.
- Combine backend unit tests and integration tests.

## Decision

Test deterministic rules, adapters and review behaviour independently. Exercise report generation through the API with synthetic CSVs, scripted model replies and substitute storage. Keep frontend testing outside this suite.

## Consequences

- The workflow can be exercised without model charges.
- These tests do not measure interpretation quality on live model responses.
