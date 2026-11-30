# Architecture decision records

Read the [V1 to V2 retrospective](../ARCHITECTURE_EVOLUTION.md) for the history behind these decisions. The numbers are retrospective references. Superseded records identify their successors.

- [ADR-001 — Give measurements a reproducible meaning across agents](0001-deterministic-computation.md) · Accepted
- [ADR-002 — Start with a file and a market action](0002-single-file-market-action.md) · Superseded by ADR-004
- [ADR-003 — Keep workflow policy behind module ports](0003-hexagonal-modules.md) · Accepted
- [ADR-004 — Generate an analytical report from a written request](0004-report-request.md) · Accepted
- [ADR-005 — Select sources using the objective and dictionary](0005-catalog-selection.md) · Accepted
- [ADR-006 — Give measurement selection to a Planner](0006-planner.md) · Superseded by ADR-009
- [ADR-007 — Run one FileAnalysis per selected file](0007-file-analysis.md) · Accepted
- [ADR-008 — Use overlapping windows for discovery](0008-chunk-discovery.md) · Accepted
- [ADR-009 — Let the Analyzer request evidence through the Asker](0009-analyzer-asker.md) · Accepted
- [ADR-010 — Combine discoveries in a report-level Analyzer](0010-global-analyzer.md) · Superseded by ADR-011
- [ADR-011 — Keep Swapper, Insighter and Data Analyzer together](0011-file-analyzer.md) · Accepted
- [ADR-012 — Assign synthesis to the Mixer and prose to the Reporter](0012-synthesis-and-reporting.md) · Accepted
- [ADR-013 — Share Critic execution and specialize its review criteria](0013-critic-flavours.md) · Accepted
- [ADR-014 — Store agent instructions in Markdown and define output contracts](0014-agent-contracts.md) · Accepted
- [ADR-015 — Analyze available periods and disclose gaps](0015-partial-coverage.md) · Accepted
- [ADR-016 — Record how each daily measurement was obtained](0016-measurement-basis.md) · Accepted
- [ADR-017 — Disclose duplicate resolution and measure its effect](0017-csv-quality.md) · Accepted
- [ADR-018 — Record model usage through AgentCall events](0018-agent-call-events.md) · Accepted
- [ADR-019 — Persist report outcomes and monitoring separately](0019-report-persistence.md) · Accepted
- [ADR-020 — Provide report history and a data explorer](0020-report-interface.md) · Accepted
- [ADR-021 — Test numerical rules and the report workflow](0021-backend-tests.md) · Accepted
- [ADR-022 — Version agent Markdown instructions](0022-agent-markdown-versioning.md) · Proposed
- [ADR-023 — Accept nested commands in the prototype](0023-nested-commands.md) · Accepted for the prototype
- [ADR-025 — Generate reports asynchronously through step events](0025-event-driven-report-generation.md) · Accepted
- [ADR-026 — Bound the Data Analyzer's time and cost](0026-data-analyzer-cost.md) · Proposed
- [ADR-027 — Write critical reports, not data recitals](0027-critical-reports.md) · Accepted
- [ADR-028 — Put each type where its owner is](0028-where-each-type-lives.md) · Accepted
- [ADR-029 — Write every finished run to outputs/ with a static viewer](0029-run-archive.md) · Accepted
- [ADR-030 — Sanitize each file when it enters the system](0030-sanitizer.md) · Proposed
