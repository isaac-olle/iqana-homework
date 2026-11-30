# ADR-023: Accept nested commands in the prototype

Status: Accepted for the prototype

## Context

Submitting text starts a report. Creating the report starts a file analysis for each selection, and each file analysis invokes agents. The current stage of a run is implicit in this chain of calls. During an Analyzer investigation, the current round, accumulated evidence and set of already requested measurements live in local variables.

## Alternatives

- Let each command invoke the next use case through its port.
- Give a workflow coordinator explicit responsibility for progress and for issuing each command.

## Decision

We chose nested commands to build the prototype quickly and keep each use case focused on its immediate responsibility. We accept the resulting hidden workflow state as design debt. Commands invoking other commands are a design smell here because the caller can trigger further model calls and writes whose progress it does not own.

## Consequences

- Following one request requires tracing several use cases and their side effects.
- If execution stops during an Asker round, resuming it requires reconstructing which measurements were requested and which evidence had already returned. Retrying the outer command can repeat work and incur additional model cost.
