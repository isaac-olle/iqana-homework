# ADR-009: Let the Analyzer request evidence through the Asker

Status: Accepted

## Context

The next useful calculation often depends on the previous answer. An OTC transfer decline discovered in a chunk called for measuring that specific interval.

## Alternatives

- Return missing measurements to the Planner.
- Let the Analyzer issue structured requests to an Asker.

## Decision

Give the Analyzer the entire catalog and dictionary on its first turn. It can ask for any catalogued column, operation and valid window. The Asker resolves requests through a calculator with a strategy per operation. Allow five evidence rounds per block.

## Consequences

- An analysis can investigate an unselected source.
- Every extra round incurs latency and model cost. Findings must cite returned measurements.
