# Architecture blueprint (Python)

How to build a module, a feature or a whole service with the architecture of Iqana v2: minimal DDD,
hexagonal modules, an event-driven workflow, pydantic, FastAPI, MongoDB and `unittest`. The rules are in
`AGENTS.md`; this document is the set of templates that implement them. Every applied template is taken
from the Iqana code and shortened; the paths point to the real file.

Blocks marked **Not applied in Iqana** are part of the architecture but Iqana has not needed them. Their
Python is a sketch of the intended shape, not code from this repository.

Replace `<module>`, `Xxx`, `xxx`.

---

## 0. Order of work

For a new service: skeleton (§1) → shared kernel (§2) → first module's domain (§3) → its use cases (§4) →
events and handlers (§5) → infrastructure adapters (§6) → HTTP (§7) → composition root (§8) → tests (§9).

For a new feature in an existing module, follow the checklists in §10.

---

## 1. Skeleton

```text
v2/
├── app.py                        uvicorn entry point: app = create_app(...)
├── Makefile                      install, mongo-up, run, test (test starts MongoDB)
├── compose.yaml                  MongoDB
├── pyproject.toml / uv.lock      fastapi, pydantic>=2, pymongo, pandas, openai-agents, uvicorn
├── JSON_CONTRACTS.md             contracts of agents, steps and the API
├── docs/adr/                     decisions (adr skill)
├── iqana/
│   ├── api.py                    create_app(...)
│   ├── bootstrap.py              composition root
│   ├── modules/<module>/{domain, domain_services, application, infrastructure}
│   └── shared/{domain, events, infrastructure, ports, errors.py}
└── tests/{unit, integration, support.py}
```

---

## 2. Shared kernel

### 2.1 Events — `iqana/shared/events/event.py`

```python
class Event(BaseModel):
    """Immutable fact that already happened. Every subclass declares its own event_type."""

    model_config = ConfigDict(frozen=True)

    event_type: str
    event_id: UUID = Field(default_factory=uuid4)
    occurred_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

    @classmethod
    def __pydantic_init_subclass__(cls, **kwargs) -> None:
        super().__pydantic_init_subclass__(**kwargs)
        default = cls.model_fields["event_type"].default
        if default is PydanticUndefined or not isinstance(default, str) or not default:
            raise TypeError(f"{cls.__name__} must define a non-empty default event_type.")

    @classmethod
    def type_name(cls) -> str:
        return cls.model_fields["event_type"].default
```

### 2.2 Shared contracts — `iqana/shared/domain/contracts.py`

```python
E = TypeVar("E", bound=Event)
EventHandler = Callable[[E], Awaitable[None]]


class EventBus(Protocol):
    def subscribe(self, event_class: type[E], handler: EventHandler[E]) -> None: ...
    async def publish(self, event: Event) -> None: ...


class ModelCallRunner(Protocol):
    async def execute(self, *, run_id: str, stage: str, attempt: int, call_kind: str, agent: str,
                      reviewed_step: bool, operation: Callable[[], Awaitable[AgentExecution[Result]]]
                      ) -> Result: ...
# also AgentGateway, Reviewer, Critic, CriticManagerPort
```

### 2.3 In-memory bus — `iqana/shared/infrastructure/in_memory_event_bus.py`

```python
class InMemoryEventBus(EventBus):
    """Each handler runs in its own task; a failing handler is logged and never stops the others."""

    def __init__(self) -> None:
        self._handlers: dict[str, list[EventHandler]] = {}
        self._tasks: set[asyncio.Task] = set()

    def subscribe(self, event_class: type[E], handler: EventHandler[E]) -> None:
        self._handlers.setdefault(event_class.type_name(), []).append(handler)

    async def publish(self, event: Event) -> None:
        for handler in self._handlers.get(event.event_type, []):
            task = asyncio.create_task(self._run(handler, event))
            self._tasks.add(task)
            task.add_done_callback(self._tasks.discard)

    async def wait_idle(self) -> None:          # tests and shutdown
        while True:
            pending = {task for task in self._tasks if not task.done()}
            if not pending:
                return
            await asyncio.wait(pending)
```

### 2.4 Errors — `iqana/shared/errors.py`

```python
class ConfigurationError(Exception):
    """The application is missing a setting it needs to run."""
```

> **Not applied in Iqana: typed application errors.**
>
> ```python
> ErrorCode = NewType("ErrorCode", str)
>
> class AppError(Exception):
>     status: ClassVar[int] = 500
>
>     def __init__(self, code: ErrorCode, description: str = "", cause: Exception | None = None,
>                  public_cause: bool = False):
>         super().__init__(description or code)
>         self.code, self.description, self.cause, self.public_cause = code, description, cause, public_cause
>
> class BadRequestError(AppError): status = 400
> class NotFoundError(AppError): status = 404
> class ConflictError(AppError): status = 409
> class ForbiddenError(AppError): status = 403
> ```
>
> Each module declares its codes in `domain/error_messages.py`; infrastructure raises plain exceptions and
> the use case wraps them (`raise NotFoundError(ErrReportNotFound) from exc`).

> **Not applied in Iqana: typed ids** — one `UUID` subclass per aggregate in `shared/domain/ids.py`, with
> `new()` and `from_string(raw)`.

---

## 3. Module domain — `iqana/modules/<module>/domain/`

### 3.1 Aggregate — `report/domain/report.py`

```python
ReportStatus = Literal["running", "completed", "failed"]


class Report(BaseModel):
    """Small own state; everything derivable is read from the steps."""

    id: UUID
    prompt: str
    requested_at: datetime
    status: ReportStatus = "running"
    steps: Steps = Field(default_factory=Steps)
    data_quality: list[dict] = Field(default_factory=list)
    report: str | None = None

    @classmethod
    def open(cls, report_id: UUID, prompt: str, requested_at: datetime) -> "Report":   # factory
        return cls(id=report_id, prompt=prompt, requested_at=requested_at)

    def record(self, step: dict) -> bool:                                               # behavior
        """Returns True only when this step ended the run, so callers never read the status to decide."""
        record = parse_step_record(step)
        steps = self.steps.add(record)
        if steps is self.steps:          # the same step twice changes nothing
            return False
        self.steps = steps
        if isinstance(record, ReporterRecord) and record.result is not None:
            self.report = record.result.text
        if self.status != "running":
            return False
        if record.status == "failed":
            self.status = "failed"
        elif isinstance(record, ReporterRecord):
            self.status = "completed"
        return self.status != "running"

    @property
    def total_duration_ms(self) -> float | None:                                        # derived
        ...

    def to_document(self) -> dict:        # infrastructure only
        ...

    @classmethod
    def restore(cls, document: dict) -> "Report":                                       # storage → aggregate
        return cls.model_validate({key: document[key] for key in
                                   ("id", "prompt", "requested_at", "status", "steps", "data_quality", "report")})
```

> **Not applied in Iqana: recorded domain events.** Add `_events: list[Event] = PrivateAttr(...)`, append an
> event in every behavior method, and expose `pull_domain_events()`; the service publishes them after
> saving (§4.2).

### 3.2 Immutable collection value object — `report/domain/steps.py`

```python
class Steps(BaseModel):
    model_config = ConfigDict(frozen=True)

    items: tuple[StepRecordValue, ...] = ()

    def add(self, record: StepRecord) -> "Steps":
        if any(item.step_id == record.step_id for item in self.items):
            return self
        return Steps(items=(*self.items, record))

    def missing_information(self) -> list[str]:
        return consolidate_information_gaps([gap for item in self.items for gap in item.missing_information])
```

### 3.3 Projection of another module, discriminated by kind — `report/domain/step_records.py`

```python
class StepRecord(BaseModel):
    model_config = ConfigDict(frozen=True, extra="allow")   # keep the payload as the step published it

    step_id: str
    kind: str
    status: Literal["completed", "failed"]
    started_at: datetime
    finished_at: datetime
    error: str | None = None
    missing_information: list[str] = Field(default_factory=list)
    agent_errors: list[StepError] = Field(default_factory=list)


class ReporterRecord(StepRecord):
    kind: Literal["reporter"] = "reporter"
    result: ReportText | None = None


StepRecordValue = Annotated[Union[ContexterRecord, FileAnalyzerRecord, MixerRecord, ReporterRecord],
                            Field(discriminator="kind")]
```

### 3.4 Result value object with factories and invariants — `step/domain/stepResults/`

```python
class ReporterStepResult(StepResult):
    kind: Literal["reporter"] = "reporter"
    result: ReportDraft | None = None

    @classmethod
    def new_succeeded(cls, *, draft: ReportDraft, input: dict, execution: ReviewedAgentResult) -> "ReporterStepResult":
        return cls(status="completed", result=draft, input=input,
                   started_at=execution.started_at or datetime.now(timezone.utc),
                   finished_at=datetime.now(timezone.utc), duration_ms=execution.duration_ms,
                   cost_usd=None, critic_steps=list(execution.critic_steps))

    @classmethod
    def new_failed(cls, *, error: str, input: dict, execution: ReviewedAgentResult | None = None) -> "ReporterStepResult":
        ...

    @model_validator(mode="after")
    def enforce_non_empty_report(self):           # the invariant lives in the object
        if self.status == "completed" and (self.result is None or not self.result.text.strip()):
            raise ValueError("The final report is empty.")
        return self
```

### 3.5 Contracts — `<module>/domain/contracts.py`

```python
class ReportRepository(Protocol):
    """Write side: the report aggregate."""
    def save(self, report: Report) -> None: ...
    def get(self, report_id: UUID) -> Report | None: ...


class ReportQueries(Protocol):
    """Read side: the documents the API serves."""
    def get(self, run_id: str) -> dict | None: ...
    def list_reports(self, limit: int = 50) -> list[dict]: ...


class StepPublisher(Protocol):
    async def publish(self, step: Step) -> None: ...
```

### 3.6 Domain service — `step/domain_services/analyze_csv_file.py`

A domain service holds logic that spans several objects and receives its ports by constructor:

```python
class AnalyzeCsvFile:
    """Run Swapper, Insighter, Asker and Data Analyzer for one selected file."""

    def __init__(self, swapper: FileSwapper, agents: FileAnalysisAgents, asker: EvidenceAsker,
                 validator: FileAnalysisValidator):
        ...

    async def execute(self, prompt, selection, source, context, catalog, run_id) -> FileAnalysis:
        steps = StepResults()
        swap_step = await self.swapper.swap(source, selection, context.start, context.end)
        steps.add(swap_step)
        insight_step = await self.agents.insighter.insight(ScannedStudy(study, swap_step.chunks, prompt), run_id)
        steps.add(insight_step)
        # ... Data Analyzer rounds with the Asker
        return FileAnalysis(file=selection.file, steps=steps)
```

> **Not applied in Iqana: Finder.** `domain_services/report_finder.py`: `find(report_id)` loads through the
> repository and raises `NotFoundError` when it is missing; use cases inject the Finder instead of the
> repository for single loads.

---

## 4. Use cases — `<module>/application/<action>/`

### 4.1 Command and package — `report/application/recorder/`

```python
# command.py
@dataclass(frozen=True)
class RecordStepCommand:
    report_id: UUID
    step: dict

# __init__.py
from .command import RecordStepCommand
from .service import RecordStep

__all__ = ["RecordStep", "RecordStepCommand"]
```

### 4.2 Service: new → get → check → set → publish — `report/application/recorder/service.py`

```python
class RecordStep:
    """Record a finished step on its report; when the step ends the run, log it and archive the run."""

    def __init__(self, repository: ReportRepository, monitoring: AgentCallMonitoring, archive: RunArchive):
        self.repository = repository
        self.monitoring = monitoring
        self.archive = archive

    async def execute(self, command: RecordStepCommand) -> None:
        report = self.repository.get(command.report_id)                          # get
        if report is None:                                                         # check
            raise LookupError(f"Report {command.report_id} was never opened.")
        ended = report.record(command.step)                                        # set: the aggregate decides
        self.repository.save(report)                                               # publish
        if ended:
            self.monitoring.log(str(command.report_id), f"run_{report.status}", time_ms=report.total_duration_ms)
            self.archive.store(report)
```

A creation use case starts with **new** (`Step.create(...)`, `Report.open(...)`), skips **get**, and ends
with save and publish:

```python
class RegisterStep:                                     # step/application/registrar/service.py
    def __init__(self, repository: StepRepository, publisher: StepPublisher): ...

    async def execute(self, command: RegisterStepCommand) -> None:
        step = Step.create(step_id=command.step_id, report_id=command.report_id, result=command.result)
        self.repository.save(step)
        await self.publisher.publish(step)
```

> **Not applied in Iqana: authorization in the use case.** The command carries `author`; after **get** the
> service calls `self.authorizer.check(report, command.author)`, which tells the aggregate to verify access.

> **Not applied in Iqana: command and query buses.** Each package adds a handler registered on the bus by
> command type; HTTP routes depend on a `CommandExecutor` (`single`, `multiple` in one unit of work) and
> dispatch queries with a typed helper.

---

## 5. Events and handlers

### 5.1 Event — `iqana/shared/events/`

```python
class ReportRequested(Event):
    event_type: Literal["report_requested"] = "report_requested"
    report_id: UUID
    prompt: str


class StepPayload(BaseModel):          # what every step event carries
    report_id: UUID
    step_id: UUID
    step: dict                         # the step's primitives


class MixerCompleted(Event, StepPayload):
    event_type: Literal["mixer_completed"] = "mixer_completed"


class StepFailed(Event, StepPayload):
    event_type: Literal["step_failed"] = "step_failed"
```

Export every event in `shared/events/__init__.py`.

### 5.2 Publisher adapter: primitives stay in infrastructure — `step/infrastructure/event_step_publisher.py`

```python
class EventStepPublisher:
    def __init__(self, event_bus: EventBus):
        self.event_bus = event_bus

    async def publish(self, step: Step) -> None:
        primitives = step.to_primitives()
        event_class = StepFailed if primitives["status"] == "failed" else _COMPLETED_EVENTS[primitives["kind"]]
        await self.event_bus.publish(event_class(
            report_id=primitives["report_id"], step_id=primitives["step_id"], step=primitives))
```

### 5.3 A module's handlers — `report/application/event_handlers.py`

```python
class ReportEventHandlers:
    """Handlers run concurrently, so the work on one report is serialized."""

    def __init__(self, open_report: OpenReport, record_step: RecordStep):
        self.open_report = open_report
        self.record_step = record_step
        self._locks: WeakValueDictionary = WeakValueDictionary()

    def subscribe(self, event_bus: EventBus) -> None:
        event_bus.subscribe(ReportRequested, self.on_report_requested)
        for event_class in STEP_EVENTS:                  # every Completed event and StepFailed
            event_bus.subscribe(event_class, self.on_step_published)

    async def on_step_published(self, event: Event) -> None:
        async with self._lock(event.report_id):
            await self.record_step.execute(RecordStepCommand(report_id=event.report_id, step=event.step))
```

### 5.4 Choreography with failure guard — `step/application/event_handlers.py`

```python
class StepEventHandlers:
    def subscribe(self, event_bus: EventBus) -> None:
        event_bus.subscribe(ReportRequested, self.on_report_requested)
        event_bus.subscribe(ContexterCompleted, self.on_contexter_completed)
        event_bus.subscribe(FileAnalysisCompleted, self.on_file_analysis_completed)
        event_bus.subscribe(MixerCompleted, self.on_mixer_completed)
        # nobody here listens to StepFailed: the chain stops

    async def on_contexter_completed(self, event: ContexterCompleted) -> None:
        async def run():
            await self.analyze_files.execute(AnalyzeFilesCommand(
                step_id=uuid4(), report_id=event.report_id, prompt=event.step["input"]["prompt"],
                context=Context.model_validate(event.step["result"])))
        await self._guard("file_analyzer", event.report_id, run)

    async def _guard(self, kind: str, report_id, run) -> None:
        """Any error preparing or running a step becomes a recorded, failed step."""
        try:
            await run()
        except Exception as exc:
            logger.exception("The %s step of report %s failed", kind, report_id)
            await self._record_failure(kind, report_id, exc)
```

> **Not applied in Iqana: outbox.** Write the aggregate and insert its events into an `outbox` collection
> in one MongoDB transaction; a poller takes pending events (`find_one_and_delete`), rebuilds each one from
> its `event_type` and publishes it on the in-memory bus. Use it when an event must survive a crash.

---

## 6. Infrastructure — `<module>/infrastructure/`

### 6.1 Write-side repository — `report/infrastructure/mongo_report_repository.py`

```python
class MongoReportRepository:
    def __init__(self, uri: str, database: str = "iqana"):
        self.client = MongoClient(uri, serverSelectionTimeoutMS=3000)
        self.client.admin.command("ping")
        self.reports = self.client[database]["reports"]
        self.reports.create_index([("created_at", ASCENDING)])

    def save(self, report: Report) -> None:
        self.reports.update_one(
            {"_id": str(report.id)},
            {"$set": report.to_document(), "$setOnInsert": {"created_at": datetime.now(timezone.utc)}},
            upsert=True)

    def get(self, report_id: UUID) -> Report | None:
        document = self.reports.find_one({"_id": str(report_id)})
        if document is None or "requested_at" not in document:
            return None
        return Report.restore(document)
```

> **Not applied in Iqana: optimistic concurrency.** Filter `save` by the loaded `version`, increment it, and
> raise `ConcurrentModification` when `matched_count == 0`; the use case maps it to a conflict.

### 6.2 Read side — `report/infrastructure/mongo_report_queries.py`

Returns the documents the API serves (`get`, `list_reports`), removing storage fields (`_id`, `created_at`).
Project only fields that do not collide (never `steps` together with `steps.items.x`).

### 6.3 Agent adapter: template method — `step/infrastructure/agents/`

```python
class ReporterAdapter(MarkdownAdapter[ReportDraft], ReviewableAdapter):
    name = "reporter"                 # prompt file prompts/reporter.md
    output_type = ReportDraft         # the JSON the model must return

    def __init__(self, gateway, call_runner, critic_manager):
        MarkdownAdapter.__init__(self, gateway)
        ReviewableAdapter.__init__(self, call_runner, critic_manager)

    def build_input(self, request: ReportBrief) -> dict:       # the only thing a subclass must provide
        return dict(mixer_inputs(request.evidence), synthesis=request.synthesis.model_dump(),
                    missing_information=request.missing_information)

    def critic_view(self, request: ReportBrief) -> dict:       # the Critic reviews what the agent read
        return self.build_input(request)

    async def report(self, brief: ReportBrief, run_id: str) -> ReporterStepResult:
        try:
            execution = await self.execute(brief, run_id=run_id, agent_name=self.name, flavour=self.name)
            return ReporterStepResult.new_succeeded(draft=execution.output, input=..., execution=execution)
        except Exception as exc:
            return ReporterStepResult.new_failed(error=str(exc) or type(exc).__name__, input=...)
```

`ReviewableAdapter.execute` runs the call through the `ModelCallRunner` (recorded in the monitoring) and the
Critic loop. An agent's output schema is an infrastructure model when the domain does not interpret it
(`FileInsights` lives in `insighter_adapter.py`).

### 6.4 Strategy — `step/infrastructure/metrics/metric_strategies.py`

```python
class MetricStrategy(Protocol):
    def calculate(self, values: pd.Series) -> MetricResult: ...


class LastStrategy:
    def calculate(self, values: pd.Series) -> MetricResult:
        return MetricResult(float(values.iloc[-1]) if not values.empty else None)

# the calculator picks one strategy per requested operation: first_last, last, range, mean, sum, change_pct
```

> **Not applied in Iqana: chain of responsibility.** A list of handlers, each with `can_process(input)`
> and `handle(input)`; the first that accepts wins, and none accepting is an error. Use it for alternative
> ways to process one request (authentication methods, input formats).

---

## 7. HTTP — `iqana/api.py`

```python
class ReportRequest(BaseModel):
    prompt: str


def create_app(build_submit_text, page: Path, data_library: SourceLibrary,
               report_queries: ReportQueries, monitoring: AgentCallQueries) -> FastAPI:
    app = FastAPI(title="Iqana v2")

    @app.post("/reports", status_code=202)
    async def request_report(request: ReportRequest):
        try:
            return await build_submit_text().execute(request.prompt)   # {"id", "status": "running"}
        except InvalidText as exc:
            raise HTTPException(422, str(exc)) from exc
        except ConfigurationError as exc:
            raise HTTPException(503, str(exc)) from exc

    @app.get("/reports/{report_id}")
    def get_report(report_id: UUID):
        report = report_queries.get(str(report_id))
        if report is None:
            raise HTTPException(404, "Report not found.")
        return report

    return app
```

> **Not applied in Iqana: resource endpoints.** Create with a client id: `@app.put("/reports/{report_id}",
> status_code=201)` returning no body; other commands `204`; existing resources by their own id; relations as
> sub-resources (`POST|DELETE /reports/{report_id}/tags/{tag_id}`).

> **Not applied in Iqana: middlewares and dependencies.** A request-id middleware, one exception handler
> that presents `AppError`s, and FastAPI dependencies for authentication (cookie or bearer strategy),
> role and typed path ids:
>
> ```python
> def report_id_param(report_id: str) -> ReportId:
>     try:
>         return ReportId.from_string(report_id)
>     except ValueError as exc:
>         raise BadRequestError(ErrInvalidReportId) from exc
>
> @app.get("/reports/{report_id}")
> def get_report(report_id: ReportId = Depends(report_id_param), author: Author = Depends(authenticate)): ...
> ```

---

## 8. Composition root — `iqana/bootstrap.py`

```python
event_bus_cache: InMemoryEventBus | None = None


def build_event_bus() -> InMemoryEventBus:           # shared singleton, built once
    global event_bus_cache
    if event_bus_cache is None:
        event_bus_cache = InMemoryEventBus()
    return event_bus_cache


def build_report_event_handlers() -> ReportEventHandlers:
    repository = MongoReportRepository(os.getenv("MONGO_URI", "mongodb://localhost:27017"),
                                       os.getenv("MONGO_DATABASE", "iqana"))
    monitoring = build_monitoring_repository()
    archive = FileRunArchive(Path(os.getenv("IQANA_OUTPUTS") or ROOT / "outputs"), monitoring)
    handlers = ReportEventHandlers(OpenReport(repository), RecordStep(repository, monitoring, archive))
    handlers.subscribe(build_event_bus())
    return handlers


async def build_event_workflow() -> None:
    build_report_event_handlers()        # before the steps, so a report is open when its first step ends
    await build_step_handlers()


async def ensure_event_workflow() -> None:            # built on the first request
    global event_workflow_built
    async with event_workflow_lock:
        if not event_workflow_built:
            await build_event_workflow()
            event_workflow_built = True
```

`app.py` calls `create_app(build_submit_text, ..., build_report_queries(), build_monitoring_repository())`.

---

## 9. Tests — follow the `tests` skill

### 9.1 Shared fakes — `tests/support.py`

```python
class MemoryReports:
    """Stores what the repository would persist, so every read goes through a stored document."""

    def __init__(self):
        self.items = {}

    def save(self, report):
        self.items[report.id] = Report.restore(report.to_document())

    def get(self, report_id):
        return self.items.get(report_id)

    def document(self, report_id):
        return self.items[report_id].to_document()


def reporter(text="done"):            # builders of typed results
    return ReporterStepResult(status="completed", result=ReportDraft(text=text),
                              started_at=NOW, finished_at=LATER, duration_ms=1, cost_usd=None)
```

### 9.2 Unit test of a use case (the domain is tested through it) — `tests/unit/test_report.py`

```python
class RecordStepTest(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.reports, self.monitoring, self.report_id = MemoryReports(), RecordingMonitoring(), uuid4()
        self.archive = RecordingArchive()
        self.record = RecordStep(self.reports, self.monitoring, self.archive)

    async def test_a_failed_step_fails_the_report_and_reports_its_error_once(self):
        await OpenReport(self.reports).execute(OpenReportCommand(self.report_id, "prompt", NOW))
        await self.record.execute(RecordStepCommand(self.report_id, primitives(failed_mixer(), self.report_id)))
        document = self.reports.document(self.report_id)
        self.assertEqual(document["status"], "failed")
        self.assertEqual([(e["event"], e["stage"]) for e in document["agent_errors"]],
                         [("workflow_failed", "mixer")])
```

### 9.3 Integration test of an infrastructure class — `tests/integration/test_mongo_repositories.py`

```python
class MongoReportRepositoryTest(MongoTestCase):         # own database per test, dropped by a cleanup
    def test_saves_and_restores_a_report_and_keeps_one_document_per_report(self):
        repository = self.track(MongoReportRepository(MONGO_URI, self.database))   # client closed at the end
        report = Report.open(uuid4(), "request", NOW)
        repository.save(report)
        report.record(primitives(contexter(), report.id))
        repository.save(report)
        self.assertEqual(repository.get(report.id), report)
        self.assertEqual(self.raw("reports").count_documents({}), 1)
```

---

## 10. Checklists

### New module (aggregate)

1. `modules/<module>/domain/`: the aggregate with its factory and restore method, value objects,
   `contracts.py` with every port.
2. `infrastructure/`: the repository (and read side if the API serves it).
3. Use cases in `application/<action>/`; `application/event_handlers.py` if it reacts to events.
4. Events in `shared/events/`, exported in `__init__.py`.
5. Wiring in `bootstrap.py`.
6. Unit tests of the use cases and handlers; integration tests of every infrastructure class.
7. ADR through the `adr` skill if it is a new decision; `JSON_CONTRACTS.md` if a contract changes.

### New use case

1. `application/<action>/command.py`, `service.py`, `__init__.py` with `__all__`.
2. `execute` in the order new → get → check → set → publish; dependencies through the constructor.
3. Wire it in `bootstrap.py`; call it from a handler or a route.
4. Unit test: success path and every failure the use case handles.

### New event reaction

1. The event in `shared/events/` if it does not exist.
2. A method in the module's handler class, subscribed in `subscribe(bus)`, that builds a command and calls a
   use case; wrap it so an error becomes a recorded failure when it starts a step.
3. Unit test calling the handler method with the event a bus would deliver.

### New agent

1. Adapter in the owning module's infrastructure (`MarkdownAdapter` + `ReviewableAdapter`), prompt file,
   Critic flavour, output schema.
2. A port in `domain/contracts.py` returning a typed step result with `new_succeeded`/`new_failed`.
3. Every call goes through the `ModelCallRunner`.
4. Integration test with a scripted gateway; a real run to check the prompt.

### New endpoint

1. Route in `api.py`, thin: input model, one application call, exception → status code.
2. Read endpoints use the read-side port; writes publish a command or event.
3. Integration test with `TestClient`.
