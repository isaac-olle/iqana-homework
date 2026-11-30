# ADR-010: Combine discoveries in a report-level Analyzer

Status: Superseded by ADR-011

## Context

Removing the Planner left a choice about which component should investigate the Insighter discoveries.

## Alternatives

- Investigate all selected files in one session.
- Give each file its own investigation.

## Decision

Initially send all completed Insighter discoveries to one report-level Data Analyzer with access to the full catalog and Asker.

## Consequences

- The Analyzer could see all discoveries at once.
- Investigation state and review belonged to the report even when a finding concerned a single file.
