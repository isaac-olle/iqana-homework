# 0025 — Generate reports asynchronously through step events

Status: Accepted

## Context

`CreateReport` runs Contexter, FileAnalyzer, Mixer and Reporter in one request and
owns the whole workflow: it adds step results, decides which failures to tolerate
and completes the `Report`. The HTTP request stays open until the final report is
ready, and every stage is coupled to the service that calls it.

## Decision

Report generation becomes a choreography. No service calls the next one.

1. `POST /reports` creates a `report_id`, publishes `ReportRequested` and returns
   immediately (`202`). Clients poll `GET /reports/{id}`.
2. Each step is a handler that reacts to the previous step's event, runs its work,
   stores its result and publishes its own event:

   ```
   ReportRequested → Contexter → ContexterCompleted
                   → FileAnalyzer → FileAnalysisCompleted
                   → Mixer → MixerCompleted
                   → Reporter → ReporterCompleted
   ```

   Any step may publish `StepFailed` instead; no later step reacts to it.
3. FileAnalyzer is one step. It keeps its parallel per-file jobs and its
   Swapper, Insighter and Data Analyzer sub-steps internally, and publishes only
   when every file has finished or failed.
4. `report` stops coordinating the workflow. Its handlers subscribe to every step event
   and record the step in the `Report` aggregate, stored in the `reports` collection the
   API reads. `completed` comes from `ReporterCompleted` and `failed` from `StepFailed`.

## Modules

- **`step` module**, with its own aggregate `Step` identified by `step_id`. Steps
  are stored in a `steps` collection, not in `reports`. A step references its
  `report_id`, its `kind` and, for per-file work, its `file`.
- **`report` module** owns the read model, the report handlers and the API
  contract. It never decides whether a step succeeded.
- Agent adapters, Critic flavours and metrics stay in the infrastructure of the
  module that owns them.

## Events

Events live in `shared/events/`, so any module can import them. Every event extends
`shared.events.Event`, a frozen Pydantic model that requires each subclass to
declare a non-empty `event_type` literal and adds `event_id` and `occurred_at`.
The bus routes by `event_type`.

The bus contract is `shared/ports/event_bus.py` (`subscribe`, `publish`). The
implementation is `InMemoryEventBus` in `shared/infrastructure/`. Each handler runs
in its own task, so a failing handler is logged and never blocks the publisher or
other subscribers. Modules receive the bus through their constructors from the
composition root. This is the consensus `AGENTS.md` requires for service
communication through shared.

## Consequences

- Handlers must be idempotent and tolerate events that arrive out of order,
  because the report can see a step event before the previous one is stored.
- Nobody owns "the report failed": the report derives it from `StepFailed`.
- The in-memory bus does not persist events. If the process stops mid-report, the
  report stays `running`. This is accepted for the prototype; replacing the bus
  with a durable broker only changes the adapter behind the port.
- The report JSON no longer arrives in the POST response. The frontend must poll,
  and `JSON_CONTRACTS.md` must describe the `steps` collection and the read model.
- `Report.start`, `add_step_result` and `complete` disappear, and `AGENTS.md` rules
  about the `Report` aggregate and `CreateReport` must be revised once this is accepted.
- `monitoring` events (`run_completed`, `run_failed`) are emitted by the report
  handler instead of `CreateReport`.

## Failures

Every step ends in a recorded result, and a failure is one too.

- An agent adapter that cannot finish returns a failed step result. `RegisterStep` stores it and publishes
  `StepFailed` with the step's status and `error`; no handler reacts to that event, so the chain stops, and
  the report module, which listens to it, records the step and marks the report `failed` with a
  `workflow_failed` error that carries the cause.
- If anything else goes wrong while a handler prepares or runs a step (an event that cannot be read, a
  missing earlier step, an error an agent did not catch), `StepEventHandlers` records that step as failed
  through the same path, so the report cannot stay `running` because of an exception.
- Two cases still leave a trace only in the log: the step store being unavailable, because there is
  nowhere to record the failure, and the process stopping mid-report, because nothing runs to record
  anything. The second one needs a recovery at startup that fails reports left `running` (open).

## Plan

1. Event base and in-memory bus in shared. *(done)*
2. `step` module: `Step` aggregate, `step_id`, `steps` collection and workflow events. *(done)*
   `Step` is created finished through `Step.create` and stores the step-specific result as
   primitives. The `registrar` use case saves it and hands it to a `StepPublisher` contract;
   `EventStepPublisher` (infrastructure) turns it into `ContexterCompleted`,
   `FileAnalysisCompleted`, `MixerCompleted`, `ReporterCompleted` or `StepFailed`. The caller
   generates `step_id` before the step starts, so it can replace `auxiliar_step_id` later.
3. Convert Contexter, FileAnalyzer, Mixer and Reporter to event handlers. *(done)*
   The step logic (use cases, domain services, agent adapters, Swapper, metrics, CSV library)
   moved to the `step` module. `Step` now wraps a typed step result. The use cases
   `contextualizer`, `analyzer`, `synthesizer` and `writer` run one step each and call `RegisterStep`.
   `StepEventHandlers` (infrastructure) subscribes them to the bus. The FileAnalyzer returns a
   `FileAnalyzerStepResult` that also carries the context, deduplicated evidence, data quality and
   consolidated gaps, so the Mixer needs no other input. The Reporter handler reads that step back
   from the steps repository. The synchronous `CreateReport` still runs beside the chain and is
   removed in phase 5.
4. Report handlers and aggregate. *(done)*
   `Report` keeps `id`, `prompt`, `requested_at`, `status`, `steps`, `data_quality` and `report`.
   `steps` is the immutable `Steps` value object of typed records, one per workflow step; gaps, errors,
   evidence, synthesis and duration are derived from them instead of stored beside them. `OpenReport`
   reacts to `ReportRequested` and `RecordStep` to every step event; it logs `run_completed` or
   `run_failed` once. `ReportEventHandlers` serializes the work per report because handlers run
   concurrently. `MongoReportRepository` writes the aggregate and `MongoReportQueries` serves the API.
   Rejected attempts known only to monitoring are not attached to `agent_errors` yet.
5. Asynchronous API and frontend polling. *(done)*
   `POST /reports` returns `202` with the `report_id` after publishing `ReportRequested`;
   `report.html` polls `GET /reports/{id}` until the status leaves `running`. `CreateReport`, the
   `Report` aggregate and the local run writer are removed. The workflow is wired on the first request,
   so a missing API key answers that request with `503`.
6. Update `JSON_CONTRACTS.md` and `AGENTS.md`, and mark this ADR Accepted. *(done)*
