# ADR-011: Keep Swapper, Insighter and Data Analyzer together

Status: Accepted

## Context

A movement originates in a particular file. Its measurements and interpretation should travel with that file to the Mixer.

## Alternatives

- Keep a global Analyzer after all scans.
- Run an Analyzer inside each FileAnalysis.

## Decision

Run Swapper, Insighter and Data Analyzer in sequence per file. Each Analyzer receives its own chunks and leads and retains full catalog access through the Asker.

## Consequences

- Each file records which measurements support its findings.
- The Mixer must reconcile overlapping interpretations across files.
