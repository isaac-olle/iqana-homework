# ADR-007: Run one FileAnalysis per selected file

Status: Accepted

## Context

A report can combine several sources with different columns, units and coverage. A file block was sometimes criticised for omitting another file’s contribution.

## Alternatives

- Coordinate every source step inside CreateReport.
- Launch an independent analysis for each selection.

## Decision

CreateReport launches concurrent file analysis jobs through a port. Each completed job produces a `FileAnalysis` value object with its source, discoveries, evidence, findings, gaps and review trace. Report owns an array of those values. They have no independent identity or repository; the Report repository persists them embedded in the aggregate.

Once the Contexter finishes, the file jobs can run concurrently. Within each job the Swapper prepares the chunks, the Insighter receives them together in one request per attempt, and the Data Analyzer follows up with the Asker. Each reviewed step waits for its own Critic. The Mixer waits for all file jobs to finish before synthesizing their results, then the Reporter writes the report.

## Consequences

- Blocks can finish with different coverage.
- Parallel blocks can request the same calculation, so report evidence is consolidated by citation key.
- All file analysis code lives in the report module; there is no separate FileAnalysis aggregate or module.
