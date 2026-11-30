# ADR-014: Store agent instructions in Markdown and define output contracts

Status: Accepted

## Context

Moving responsibilities between agents made it hard to tell what a caller supplied and what a reviewer could require.

## Alternatives

- Embed instructions in adapter code.
- Load Markdown instructions and validate structured outputs.

## Decision

Load English Markdown instructions from agent infrastructure. Describe role, objective, inputs, constraints and output. Use typed output schemas and document exchanged payloads in JSON_CONTRACTS.md.

## Consequences

- Prompt changes can be reviewed alongside schemas.
- Examples and instructions need updating whenever an adapter changes.
- Tracking the exact instructions used for a historical call is a [proposed follow-up](0022-agent-markdown-versioning.md).
