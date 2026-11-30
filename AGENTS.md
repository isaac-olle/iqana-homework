# Project rules for coding agents

Iqana v2 is a Python 3.11+ service: pydantic models, FastAPI, MongoDB, `unittest`, and an in-memory event
bus. The architecture is minimal DDD with hexagonal modules and an event-driven workflow; it is the same
architecture as the Go project `gas-backoffice`, expressed with Python patterns.

How to read the rules:

- A rule without a marker is applied in Iqana; the example points to real code.
- A block marked **Not applied in Iqana** belongs to the architecture but this project has not needed it yet.
  It stays here so the next person knows the intended shape. Apply it when the need appears, and record
  that in an ADR.

`docs/architecture-blueprint.md` has the Python templates for every piece (aggregate, value object, use
case, event, handlers, repository, adapter, route, wiring, tests). Read it before creating a module,
aggregate, use case or endpoint.

## Scope

- `v1/` is the earlier implementation. Current development is in `v2/`. Preserve V1 unless the task
  explicitly concerns it.
- Keep changes focused on the request. Before adding an agent, use case, aggregate or shared abstraction,
  identify the responsibility it owns in the existing flow.
- Code, comments, docs and ADRs are written in English. Talk to the user in their language.

## 1. Layout

A module owns exactly one aggregate. Every module has the same shape:

```text
v2/iqana/
├── modules/<module>/                  report, step, text
│   ├── domain/                        aggregate, value objects, typed results, projections
│   │   └── contracts.py               every port the module's infrastructure implements (Protocols)
│   ├── domain_services/               domain logic that spans objects (step: analyze_csv_file.py)
│   ├── application/
│   │   ├── <action>/                  one use case: __init__.py, command.py | query.py, service.py
│   │   └── event_handlers.py          the module's subscriptions to the event bus
│   └── infrastructure/                Mongo repositories, agent adapters, CSV, metrics, publishers
├── shared/
│   ├── domain/contracts.py            ports shared infrastructure implements
│   ├── events/                        every event, extending Event
│   ├── infrastructure/                event bus, model gateway, Critic
│   ├── ports/                         data types the shared ports exchange
│   └── errors.py
├── bootstrap.py                       composition root
└── api.py                             HTTP routes (create_app)
v2/tests/unit/, v2/tests/integration/, v2/tests/support.py
```

- A use-case directory holds only `__init__.py`, `service.py` and the applicable `command.py` or `query.py`.
  Another file needs to be discussed and justified. `__init__.py` exports the public types with `__all__`.
- Use-case directories are named after the action as an agent noun: `registrar/`, `opener/`, `recorder/`,
  `contextualizer/`, `analyzer/`, `synthesizer/`, `writer/`.
- The domain never imports `application/`. `shared/` holds no aggregate roots.

## 2. Aggregates

- One aggregate per module, a pydantic `BaseModel`. Create it only through a classmethod factory that sets
  the initial lifecycle state (`Report.open(...)`, `Step.create(...)`); rebuild it from storage only through
  a restore classmethod (`Report.restore(document)`). Nothing else calls the constructor or
  `model_validate` on an aggregate.
- Behavior lives in methods that keep the invariants (`Report.record(step)` updates status, report text and
  data quality, and ignores a step it already has). Invariants belong in the factory or in a
  `model_validator`, so an invalid object cannot exist; a domain-level `validate_*` function is a smell.

> **Not applied in Iqana: domain events recorded by the aggregate.** In the reference architecture every
> behavior method records an event and the service publishes them after saving:
>
> ```python
> class Scope(BaseModel):
>     _events: list[Event] = PrivateAttr(default_factory=list)
>
>     def disable(self) -> None:
>         self.enabled = False
>         self._events.append(ScopeDisabled(scope_id=self.id))
>
>     def pull_domain_events(self) -> list[Event]:
>         events, self._events = self._events, []
>         return events
> ```
>
> Iqana's aggregates do not record events: `RegisterStep` publishes a finished step through the
> `StepPublisher` port.

### Parent and child aggregates

- The child holds its parent's id, fixed at creation. **The child is the only source of truth for the
  relation.**
- The parent may keep a projection of its children only when it saves a real cost (a join, an extra call on
  a frequent read). That projection is a read cache changed only by event handlers reacting to the child's
  events, never by a command.
- A reaction that changes another aggregate goes through its normal cycle: load → behavior method → save.
- **Iqana:** each `Step` (step module) belongs to one report through its `report_id`; the `steps`
  collection is the source of truth. `Report.steps` is the parent's projection, fed only by step events
  through `RecordStep`. `FileAnalysis` is a value object inside the FileAnalyzer step, not a child aggregate.

## 3. Value objects

- Frozen pydantic models or frozen dataclasses that validate on construction (`model_validator`,
  `Field(...)` constraints). Immutable collections return a new instance: `Steps.add(record)` returns a new
  `Steps`, and returns the same one when the step is already there.
- Results with variants are a discriminated union on `kind` (`StepOutcome`, `StepRecordValue`) and are
  built through named factories that keep their invariants (`MixerStepResult.new_succeeded(...)`,
  `new_failed(...)`; a completed `ReporterStepResult` must have text).

> **Not applied in Iqana: typed ids.** Ids are plain `UUID`. The reference uses one id type per aggregate,
> so a step id can never be passed where a report id is expected:
>
> ```python
> class ReportId(UUID):
>     @classmethod
>     def new(cls) -> "ReportId": return cls(str(uuid4()))
>
>     @classmethod
>     def from_string(cls, raw: str) -> "ReportId": return cls(raw)   # raises ValueError on a bad id
> ```

## 4. Projections

- A projection is a small, read-only view of another module's aggregate that this module needs. It lives in
  the module's domain, with the fields the module reads typed and the rest kept as given.
- **Iqana:** `report/domain/step_records.py`: `StepRecord` (common interface of a step) and one subtype per
  step kind, parsed from the step's primitives.

> **Not applied in Iqana: projection ports.** When a use case needs a few fields of another module's
> aggregate to decide something, it reads them through its own port and repository, never through the
> other module's service:
>
> ```python
> class ClientProjectionRepository(Protocol):          # in the module's domain/contracts.py
>     def find(self, client_id: UUID) -> ClientProjection | None: ...
> ```

## 5. Tell, don't ask

- Callers tell an aggregate or value object what to do; they do not read its state to decide for it
  (`report.record(step)` decides the new status, not the caller).
- Accessors exist for wiring and for the document the infrastructure persists, not for decisions made
  outside the object.

## 6. Use cases

- `command.py`: a frozen dataclass with the use case's input. `service.py`: a class whose constructor
  receives every dependency and an `async def execute(self, command)` method.
- **The order inside `execute` is new → get → check → set → publish:**
  1. **new**: build typed values from the command's raw input.
  2. **get**: load what is needed, once per request.
  3. **check**: invariants that span objects, authorization.
  4. **set**: call the aggregate's behavior method or factory.
  5. **publish**: save, then announce (publish events, log the end of a run).
  `RecordStep`: get the report → check it was opened → `ended = report.record(step)` → save → if the run
  ended, log `run_completed` or `run_failed` and archive it to `outputs/` (ADR-0029).
  `RegisterStep`: new `Step.create(...)` → save → publish.
- Services never construct their dependencies; `bootstrap.py` builds and injects them.
- A service depends only on contracts owned by its module (`domain/contracts.py`). It never calls another
  module's infrastructure or a shared port directly; modules talk through events.

> **Not applied in Iqana: Finders.** The reference loads an aggregate through a domain service that maps
> "not found" to a typed error, so services do not repeat that check:
>
> ```python
> class ReportFinder:                                   # domain_services/report_finder.py
>     def __init__(self, repository: ReportRepository): self.repository = repository
>
>     def find(self, report_id: UUID) -> Report:
>         report = self.repository.get(report_id)
>         if report is None:
>             raise NotFoundError(ErrReportNotFound, f"report {report_id} not found")
>         return report
> ```
>
> `RecordStep` does the check inline (`LookupError`).

> **Not applied in Iqana: explicit author and authorization.** There are no users. In the reference a
> protected use case receives the caller (`author`) in its command, and a shared domain service checks access
> on the already-loaded aggregate (`authorizer.check(report, command.author)`), which tells the aggregate to
> verify it (`report.ensure_access(author.subscription_ids)`).

## 7. Commands, queries and execution

- **Iqana is an execution workflow, so it is a choreography of events (ADR-0025):** `POST /reports`
  publishes `ReportRequested`; each step's handler runs its use case and registers a `Step`; the report
  module records every step event. Writes go through `ReportRepository`; reads through `ReportQueries`
  (the API's read side). Commands and queries are separate types even without buses.

> **Not applied in Iqana: command and query buses.** In a configuration-style REST service (create, change,
> delete resources) every write is a command dispatched through a bus, every read a query, and each command
> runs in a unit of work:
>
> ```python
> class CommandBus(Protocol):
>     async def dispatch(self, command: Command) -> None: ...
>     def register(self, command_type: type[Command], handler: CommandHandler) -> None: ...
>
> class CommandExecutor:                                  # what HTTP routes depend on
>     async def single(self, command): await self.bus.dispatch(command)
>     async def multiple(self, *commands):                # one transaction for all of them
>         async with self.unit_of_work():
>             for command in commands: await self.bus.dispatch(command)
> ```

## 8. Events

- Every event extends `shared.events.Event` (frozen pydantic) and declares
  `event_type: Literal["..."] = "..."`; a subclass without it cannot be defined. Names are `snake_case` past
  facts (`report_requested`, `contexter_completed`, `step_failed`).
- Step events carry the step's primitives (`StepPayload`: `report_id`, `step_id`, `step`), so subscribers
  never read another module's storage.
- Each module subscribes in one class in `application/event_handlers.py` with a `subscribe(bus)` method;
  each handler builds a command and calls a use case.
- A failed step publishes `StepFailed`. No step handler listens to it, so the chain stops; the report module
  listens, records the step and marks the report `failed` with the cause. Any exception inside a step handler
  is recorded as a failed step (`StepEventHandlers._guard`).
- The report handlers serialize the work on one report with an `asyncio.Lock` per report, because the bus
  runs handlers concurrently.
- `InMemoryEventBus` runs each handler in its own task and logs a handler's exception without stopping the
  others; `wait_idle()` waits for every handler, including those started by other handlers.

## 9. Outbox

> **Not applied in Iqana.** Events live only in memory: if the process stops mid-report, the report stays
> `running` (ADR-0025). The outbox makes an event as durable as the write that caused it:
>
> ```python
> async def register(self, step: Step) -> None:
>     with self.client.start_session() as session:
>         with session.start_transaction():               # the write and its events commit together
>             self.steps.update_one({"_id": ...}, {"$set": ...}, upsert=True, session=session)
>             self.outbox.insert_one({"event": event.model_dump(mode="json")}, session=session)
>
> # A poller takes pending rows one by one (find_one_and_delete), rebuilds the typed event from its
> # event_type and publishes it on the in-memory bus.
> ```
>
> Apply it when an event must never be lost or published without its write.

## 10. Repositories

- Each port is a `Protocol` in the module's `domain/contracts.py`; the Mongo adapter lives in
  `infrastructure/`. `save` is an upsert of the aggregate's document; `get` restores it through the
  aggregate's restore method and returns `None` when it does not exist.
- The write side and the read side are separate contracts: `ReportRepository` (`save`, `get` of the
  aggregate) and `ReportQueries` (the documents the API serves). `StepRepository` stores steps;
  `MongoMonitoringRepository` stores model-call events.
- Infrastructure raises or returns plain errors; the application decides what they mean.

> **Not applied in Iqana: optimistic concurrency.** Iqana serializes work on one report with a lock. When
> several processes load, change and save the same aggregate, add a `version` and check it on save:
>
> ```python
> result = self.reports.update_one({"_id": doc["id"], "version": doc["version"]},
>                                  {"$set": {**doc, "version": doc["version"] + 1}})
> if result.matched_count == 0:
>     raise ConcurrentModification(doc["id"])            # the service turns it into a conflict
> ```

> **Not applied in Iqana: criteria and soft delete.** Searches are expressed with a small `Criteria` object
> translated by the adapter (with field names validated), and deletion sets `deleted_at` while every read
> filters it out. Iqana never deletes reports or steps.

## 11. Primitives only in infrastructure

- `to_primitives()` (step results, `Step`) and `to_document()` (`Report`) are called only by
  infrastructure: repositories, publishers, the API layer. Application and domain code work with typed
  objects.
- JSON exposed over HTTP uses `snake_case` keys.

## 12. Errors

- Iqana uses Python exceptions: `ValueError` for invalid values, `LookupError` for something missing,
  `ConfigurationError` (`shared/errors.py`) for a missing setting. A step that cannot finish returns a failed
  step result with its `error`, which becomes the report's cause. `api.py` maps exceptions to HTTP status
  codes (`422` invalid text, `503` configuration, `502` anything else).

> **Not applied in Iqana: typed application errors.** The reference gives every error a type and a code
> declared per module, with a description and private or public causes; one exception handler presents
> them:
>
> ```python
> ErrReportNotFound = ErrorCode("REPORT_NOT_FOUND")      # modules/report/domain/error_messages.py
>
> class AppError(Exception):
>     status: ClassVar[int] = 500
>     def __init__(self, code: ErrorCode, description: str = "", cause: Exception | None = None): ...
>
> class NotFoundError(AppError): status = 404
>
> @app.exception_handler(AppError)                       # presenter: one place maps type → status
> async def present(request, error: AppError): return JSONResponse({"code": error.code, ...}, error.status)
> ```

## 13. HTTP and patterns

- `api.create_app(...)` receives its dependencies (the text submitter, the report queries, the monitoring);
  routes stay thin: build the input, call one application entry point, map the result.
- `POST /reports` answers `202` with the report id; `GET /reports/{id}`, `GET /reports`,
  `GET /reports/{id}/events|usage`.
- Patterns in use:
  - **Strategy:** `MetricStrategy` (`step/infrastructure/metrics/metric_strategies.py`), one class per
    measurement operation.
  - **Template method:** `MarkdownAdapter` and `ReviewableAdapter` define how an agent is called and
    reviewed; each adapter only provides `build_input` (and `critic_view` when the Critic must see the
    agent's input).
  - **Adapter:** every agent, the CSV library, the Mongo repositories behind the module ports.
  - **Observer:** the event bus and the modules' handler classes.

> **Not applied in Iqana: endpoint shape of a resource API.** Create is a `PUT` with a client-generated id
> and the creation context in the path (`PUT /projects/{project_id}/reports/{report_id}` → `201`, no
> body); an existing resource is addressed by its own id only (`GET|DELETE /reports/{report_id}`,
> `PATCH /reports/{report_id}/name`); relations are sub-resources (`POST|DELETE
> /reports/{report_id}/tags/{tag_id}`); other commands answer `204`. A new create endpoint in Iqana should
> be `PUT /reports/{report_id}`.

> **Not applied in Iqana: middlewares and chain of responsibility.** A request passes through FastAPI
> middlewares (request id, error presenter) and dependencies (authentication, role, path ids parsed into
> typed ids). Authentication picks its **strategy** by origin (cookie or bearer). A **chain of
> responsibility** tries handlers in order until one accepts the input:
>
> ```python
> class ClientAuthentication:
>     def __init__(self, *methods: AuthenticationMethod): self.methods = methods
>
>     async def authenticate(self, credentials):
>         for method in self.methods:
>             if method.can_process(credentials):
>                 return await method.authenticate(credentials)
>         raise UnauthorizedError(ErrNoAuthenticationMethod)
> ```

## 14. Composition root

- `v2/iqana/bootstrap.py` builds everything: repositories → domain services → use cases → event handlers
  (subscribed to the bus) → the API. Shared singletons are cached in module-level variables and built once.
- The event workflow is built on the first request (`ensure_event_workflow`), so a missing API key is
  reported to that request instead of stopping the server.
- Critic flavours are loaded at startup: a change to a Critic prompt needs a server restart. Agent prompts are
  read on every call.

## 15. Tests

Follow the `tests` skill (`.claude/skills/tests/`).

- **Unit tests cover the application:** use cases and event handlers, with small fakes of the contracts
  (`tests/support.py`: `MemorySteps`, `MemoryReports`, `RecordingPublisher`, `FakeBus`), no `MagicMock`.
- **There are no tests of domain classes:** aggregates, value objects and step results are tested through
  the use case that uses them.
- **Integration tests cover infrastructure classes** against the real component (MongoDB, CSV files with
  pandas, asyncio, FastAPI's `TestClient`) and remove every trace they leave (`MongoTestCase` gives each test
  its own database and drops it; temporary folders; closed clients).
- `make test` from `v2/` (starts MongoDB); run each new test module alone too; `uvx ruff check --select
  F821,F401 --no-cache iqana tests`.

## 16. Iqana specifics

- Keep numerical processing deterministic. Agents request measurements and interpret results; Python
  computes them and records source, window and temporal basis.
- Report generation (ADR-0025): `step` owns Contexter, FileAnalyzer, Mixer and Reporter. The
  `AnalyzeCsvFile` domain service runs Swapper → Insighter → Data Analyzer and its Asker loop; the Data
  Analyzer can inspect the complete catalog. There is no Planner.
- Every model call (agent or Critic) goes through the `ModelCallRunner`, so it is recorded in the monitoring.
  Modules provide their Critic flavour and acceptance threshold. Agent adapters and module-specific Critic
  flavours live in the infrastructure of their module; shared owns the reusable Critic, reviewed-step
  orchestration, common Critic instructions, and the gateway port and adapter.
- Contracts that shared infrastructure implements (`AgentGateway`, `EventBus`, `Critic`,
  `CriticManagerPort`, `ModelCallRunner`, `Reviewer`) live in `shared/domain/contracts.py`;
  `shared/ports/` keeps only the data types they exchange.
- Formats the domain does not interpret (an agent's JSON schema, scan chunks) live in the adapter that
  defines them and travel through the domain as primitives (ADR-0028).
- Reports interpret, not only describe (ADR-0027): metrics are explained from the dictionary; hypotheses
  about participants or causes are labelled, tied to named proxies, with contradicting evidence, what would
  confirm them and a confidence; external context only when labelled and without figures; no internal stage
  names in the report.
- Before moving a DTO into a module's domain, explain its domain responsibility and discuss it with the user.

## Known deviations

Places where the code does not follow these rules yet. Do not copy them; fix them when you work there.

- `AgentCall` is a second aggregate inside the report module; it should move out when monitoring is
  redesigned.
- `validate_synthesis` is still a standalone function used by the Mixer adapter.
- The Contexter step cannot be restored from storage (its catalog is not stored).
- `POST /reports` creates with a server-generated id instead of `PUT` with a client id.

## Changes and documentation

- Preserve inputs and outputs unless the request changes them. When a contract changes, update
  `v2/JSON_CONTRACTS.md` and the affected agent Markdown.
- Architectural decisions go in `v2/docs/adr/` through the `adr` skill (`.claude/skills/adr/`). An ADR
  marked `Proposed` is pending work, not a rule. Keep `v2/docs/ARCHITECTURE_EVOLUTION.md` concise.
- Run `make test` from `v2/` for backend changes. Frontend tests are outside the suite. Prove prompt and
  model behavior with a real run and say so; never claim a test proves it.
