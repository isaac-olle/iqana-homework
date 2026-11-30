# 0028 — Put each type where its owner is

Status: Accepted

## Context

Moving the report to a chain of steps (ADR-0025) left the code organised by where it had been written,
not by what it is. By the time the chain worked, the `step` module showed several problems:

- `application/` held loose data files (`inputs.py`, `file_analysis_inputs.py`, `file_analysis_contracts.py`)
  that the domain and its contracts imported, so the domain depended on the layer above it.
- `analysis.py` held two unrelated things: the Reporter's text and the "missing API key" error.
- `file_analysis.py` mixed the output of two different steps (the Swapper's scan and the Insighter's leads).
- Agent output validators were loose `validate_*` functions in the domain, which `AGENTS.md` calls a smell.
- The contracts that shared infrastructure implements were spread over three files in `shared/ports/`,
  next to the data types they exchange.
- The domain knew the exact JSON of the Swapper and the Insighter, formats that exist because of the
  prompt, not because of the business.
- The report kept a list of untyped dictionaries and several fields that were copies of what the steps
  already held.

## Decision

1. **The domain never imports `application/`.** The agent input types (`inputs.py`,
   `file_analysis_inputs.py`) and the measurement vocabulary (`evidence.py`: `Measurement`,
   `EvidenceRequest`, `AnalysisTurn`) live in `step/domain/`. `application/` holds only use cases and the
   event handlers, which are wiring.
2. **A step's payload lives with its step result.** `ReportDraft` is in `reporter_step_result.py`.
   `ConfigurationError` is not a domain concept and moved to `shared/errors.py`. `analysis.py` is gone.
3. **Formats the domain does not interpret belong to the adapter that defines them.** `ScanChunk` and
   `ColumnScan` are in the Swapper (`swapper.py`); `FileInsights` and `CandidateInsight` are in the
   Insighter adapter. The domain step results keep that data as primitives (`SwapperStepResult.chunks` is
   a list of dictionaries, `InsighterStepResult.result` a dictionary). The Swapper and the Insighter now
   return their step results, like the Contexter, the Mixer and the Reporter, so `AnalyzeCsvFile` only
   sequences them and runs the Data Analyzer loop. The Data Analyzer's `AnalysisTurn` stays in the domain
   because that loop decides on its evidence requests.
4. **Output validators are an infrastructure class behind a domain contract.**
   `FileAnalysisOutputValidator` implements `FileAnalysisValidator`. The Insighter adapter calls
   `validate_insights`; the domain service calls `validate_analysis` through the contract. The
   `AnalyzeCsvFile` service receives the validator by constructor.
5. **Contracts are together.** Infrastructure contracts of the `step` module are in
   `step/domain/contracts.py`; those of the `report` module in `report/domain/contracts.py`; those that
   shared infrastructure implements (`AgentGateway`, `EventBus`, `Reviewer`, `Critic`,
   `CriticManagerPort`, `ModelCallRunner`) in `shared/domain/contracts.py`. `shared/ports/` keeps only the
   data types they exchange.
6. **The `Report` aggregate is small.** It stores `id`, `prompt`, `requested_at`, `status`, `steps`,
   `data_quality` and `report`. `steps` is an immutable `Steps` value object of typed records, one per
   workflow step; gaps, errors, evidence, synthesis and duration are derived from them. The write side
   (`ReportRepository`) and the read side the API uses (`ReportQueries`) are separate contracts.
7. **Steps are typed; primitives stay at the edge.** `Step` wraps a typed step result with its `step_id`
   and `report_id`. Only infrastructure calls `to_primitives()`.

## Alternatives considered

- **Keep the data types in `application/`.** It matches the old layout but leaves the domain depending
  upward, which is the problem being solved.
- **An anticorruption layer for every agent.** Each adapter would translate its JSON into a small domain
  type. It isolates the domain from every prompt, but costs a translation for each of five agents. Done
  only for the Swapper and the Insighter, whose formats the domain never uses.
- **Leave the Protocols in `shared/ports/`.** Works, but a folder called ports then holds data types and
  the contracts are far from the `domain/contracts.py` files the rules ask for.

## Consequences

- The domain holds no agent format except `AnalysisTurn`; changing the Insighter's JSON touches its
  adapter and its validator, not the domain.
- Opaque dictionaries lose type checking inside the domain. The adapters validate them when they build
  them, and the validator reads them back through the adapter's own models.
- `ScannedStudy` now carries the prompt, because the Insighter adapter builds its step result.
- Many imports moved; the real runs after each move are what proved they still worked.

## What real runs caught

Unit tests with doubles passed while two bugs were live, and a run with the real model found them:
`bootstrap.py` used `ReportReviewer` without importing it, and the history query projected both `steps`
and `steps.items.agent_errors`, which MongoDB rejects. Critic prompts are also loaded once at startup, so a
change to one needs a restart (ADR-0027).

## Still open

- `shared/ports/` keeps data types that are not all the same kind: `Context`, `Catalog` and `Findings` are
  vocabulary of the domain, while `Review` and `ModelUsage` are closer to transport.
- `validate_synthesis` is still a function used by the Mixer adapter.
- The Data Analyzer still depends on `AnalysisTurn` and its loop could use an anticorruption layer.
- The `Report` document stores the file analyses twice (inside the FileAnalyzer step and as a derived field).
- The README at the repository root still describes the old layout.
