# ADR-022: Version agent Markdown instructions

Status: Proposed

## Context

Agents load their instructions from Markdown files. Editing a file can change how the same agent interprets the same evidence. Monitoring records the agent and model for a call, but currently leaves the prompt revision unknown. This makes it difficult to investigate a change in report quality across runs.

## Alternatives

- Infer the instructions from the deployment revision and repository history.
- Maintain a prompt revision for each distinct set of instructions and record it on each call.

## Decision

Introduce an immutable, retrievable revision for each agent’s Markdown instructions. Record the revision used by each model call in monitoring. For a Critic call, identify both the shared instructions and the stage flavour used to compose the prompt. Implementation is pending.

## Consequences

- A reviewer could retrieve the instructions behind a particular finding or rejection.
- Evaluations could compare two prompt revisions against the same inputs.
- Historical revisions would need to remain available for as long as their runs are retained.
