# Iqana: a multi-agent research workflow

Iqana takes a written research request, such as "a report on BTC from 2020 to 2025, focused on volume and
on-chain valuation". It then runs a team of agents over the Glassnode and Binance futures files. The agents
choose sources, scan them, ask Python for exact measurements, review each other's work and write a
critical report. Every finished run is written to `v2/outputs/<run_id>/` with a static viewer.

- **Current version:** `v2/`.
- **Earlier version:** `v1/` analyses one CSV per run. [How v1 became v2](v2/docs/ARCHITECTURE_EVOLUTION.md)
  explains why it changed.
- **Decisions:** the [architecture decision records](v2/docs/adr/README.md) explain why each choice was made.
- **Contracts:** [JSON_CONTRACTS.md](v2/JSON_CONTRACTS.md) holds the JSON contracts of agents, steps and the API.

## Quick start

You need [uv](https://docs.astral.sh/uv/) and Docker. Python 3.11 or newer is installed by uv.

```sh
cd v2
make install        # one-command setup: Python dependencies
make run            # single entry point: starts MongoDB and the service on http://127.0.0.1:8002
```

1. Put `OPENAI_API_KEY=...` in `v2/.env`. `OPENAI_MODEL` is optional; the default is `gpt-4.1-mini`.
2. Open <http://127.0.0.1:8002> and send a request, or call the API directly:

```sh
curl -s -X POST http://127.0.0.1:8002/reports -H 'content-type: application/json' \
     -d '{"prompt": "Report on ETH price in 2024"}'
```

The request answers `202` with the run id while the agents work. The page shows the report, the run's
history and a data explorer.

When the run finishes, successfully or not, these files appear:

| File | Content |
|---|---|
| `v2/outputs/<run_id>/report.md` | The final report, or why the run failed. |
| `v2/outputs/<run_id>/run.json` | Every step with its input, output, measurements, Critic reviews and errors, plus every model-call event. |
| `v2/outputs/<run_id>/viewer.html` | A static run viewer that opens from disk, without the server. |

For reference, one real run ("report on ETH, price only", 2020–2026) took 2 min 35 s, made 18 model calls and
cost about $0.04 with `gpt-4.1-mini`.

Settings:

| Variable | Default | Purpose |
|---|---|---|
| `OPENAI_API_KEY` | — | Required for real runs. |
| `OPENAI_MODEL` | `gpt-4.1-mini` | Model for every agent. |
| `IQANA_LIBRARY` | `v1/Iqana_Software_Engineer_Take-Home` | Folder with `data_dictionary.md` and `data/*.csv`. |
| `IQANA_OUTPUTS` | `v2/outputs` | Where finished runs are written. |
| `MONGO_URI`, `MONGO_DATABASE` | `mongodb://localhost:27017`, `iqana` | Storage for reports, steps and monitoring. |

`make test` runs the unit and integration tests. It starts MongoDB and needs no API key.

## How a report is generated

Generation is a choreography of events ([ADR-025](v2/docs/adr/0025-event-driven-report-generation.md)).
Each step reacts to the previous step's event, stores itself as a `Step` and publishes its own event. The
report module listens to every step event and keeps the report the API serves.

```text
POST /reports ─► ReportRequested
                  ├─► report module opens the report (status: running)
                  └─► Contexter ─► ContexterCompleted
                                    └─► FileAnalyzer (one job per selected file, in parallel)
                                          Swapper → Insighter → Data Analyzer ⇄ Asker (≤ 5 rounds)
                                        ─► FileAnalysisCompleted
                                              └─► Mixer ─► MixerCompleted
                                                            └─► Reporter ─► ReporterCompleted
Any step that cannot finish ─► StepFailed: no step reacts, the chain stops, the report is marked failed.
Every step event ─► report module records it; at the end of the run it writes outputs/<run_id>/.
```

Every agent's output is reviewed by the Critic before it is accepted. A rejected output goes back to its agent
with the feedback, up to four retries.

## Agents, and why six

| Agent | Role | Why it is separate |
|---|---|---|
| **Contexter** | Reads the request, the catalog (files, columns, per-column coverage) and the data dictionary. Returns the asset, interests, objective, inclusive UTC dates, the files and columns to analyse, and what is missing. | Choosing sources is a different decision from analysing them. It runs once per report and bounds the rest of the work ([ADR-005](v2/docs/adr/0005-catalog-selection.md)). |
| **Insighter** | Reads compact, overlapping window summaries of one file and points out movements worth investigating, with more weight on recent windows. | Discovery over a long series needs a cheap, broad pass before precise measurement ([ADR-008](v2/docs/adr/0008-chunk-discovery.md)). |
| **Data Analyzer** | Turns the Insighter's leads into findings. It decides which exact measurements it needs, across the whole catalog, and asks for them in rounds. | It is the only agent that decides which tools to call, because each result can change the next question. This replaced a Planner that chose all measurements up front ([ADR-009](v2/docs/adr/0009-analyzer-asker.md)). |
| **Mixer** | Combines the findings of every file over compatible periods and resolves overlaps and contradictions. | Cross-file synthesis is a different task from per-file analysis and from writing prose ([ADR-012](v2/docs/adr/0012-synthesis-and-reporting.md)). |
| **Reporter** | Writes the report. It interprets, does not only describe: it explains metrics from the dictionary, labels hypotheses with their evidence, what contradicts them, what would confirm them and a confidence. | Writing for a reader is separate from deciding what is true ([ADR-027](v2/docs/adr/0027-critical-reports.md)). |
| **Critic** | Reviews every agent's output against its inputs, with a flavour (criteria and acceptance threshold) per agent. | One reusable reviewer keeps the review mechanism in one place. The flavours keep the criteria specific ([ADR-013](v2/docs/adr/0013-critic-flavours.md)). |

The number is the result of removing agents that did not earn their place:

- **Planner:** removed. It fixed the measurements before any result was seen, so the Data Analyzer could not
  follow a lead ([ADR-006](v2/docs/adr/0006-planner.md) → [ADR-009](v2/docs/adr/0009-analyzer-asker.md)).
- **Report-level analyzer:** removed. A movement starts in one file, so its measurements and interpretation
  now stay with that file's Data Analyzer, and the Mixer reconciles the files
  ([ADR-010](v2/docs/adr/0010-global-analyzer.md) → [ADR-011](v2/docs/adr/0011-file-analyzer.md)).
- **Deterministic components:** the work that needs no judgement is plain Python, not an agent: windowing
  (Swapper), measurement (Asker and metric calculator) and CSV validation.
- **Fewer agents:** that would merge decisions that need different inputs, such as selection with analysis,
  or synthesis with prose. It would also make the Critic's criteria vaguer.

## Deterministic tools and how agents use them

Agents never compute numbers themselves ([ADR-001](v2/docs/adr/0001-deterministic-computation.md)).

- **Evidence requests:** the Data Analyzer returns `evidence_requests`, each with `file`, `column` and
  `operation`, plus an optional inclusive `start` and `end`. The operation is one of `first_last`, `last`,
  `range`, `mean`, `sum` or `change_pct`.
- **The Asker:** it checks each request against the catalog and the report's dates. Then it runs the metric
  calculator, which uses one Strategy class per operation, and returns the rows.
- **Rounds:** the Data Analyzer sees the results and decides whether to ask again. It stops when it has
  checked the plausible links, or after five rounds; the limit is recorded as a gap.
- **What each measurement records:** its window, valid days, first and last day with data, and its
  *temporal basis*, meaning how a daily value was obtained from hourly data
  ([ADR-016](v2/docs/adr/0016-measurement-basis.md)). It also records the data-quality issues that affect it.
- **Swapper:** it builds the window summaries the Insighter reads. It is called by the workflow, not by an
  agent.

## Assumptions about the input data

| Assumption | Detail |
|---|---|
| Snapshots | The files are static snapshots, not live feeds. |
| Authority | `data_dictionary.md` is the authority for meanings and units. A CSV without a dictionary entry is not used. |
| File families | Files are recognised by name prefix: `btc_glassnode_*` (daily), `binance_futures_close_price_*` (hourly close) and `binance_futures_quote_asset_volume_*` (hourly quote volume). Any other file is reported as unavailable. |
| Timestamps | All timestamps are UTC. Glassnode rows are daily observations at 00:00 (`m/d/y H:M`). Binance rows are hourly candle open times (`Y-m-d H:M:S`). |
| Daily close | A day's close is the close of the hourly candle that opens at 23:00 UTC. |
| Daily volume | A day's volume is the sum of its 24 hourly candles. A day with fewer than 24 valid hours has no volume, rather than a partial sum. |
| Empty and invalid cells | An empty cell means "not observed", never zero; nothing is imputed. Non-numeric, infinite, non-positive prices and negative volumes are invalid and reported. |
| Coverage | Coverage is tracked per column, because Glassnode metrics start on different dates. A request is analysed over the period that exists, and the gap is stated ([ADR-015](v2/docs/adr/0015-partial-coverage.md)). |
| Duplicate timestamps | Calculations keep the last row. Identical duplicates are reported as information; conflicting ones as errors, and the effect of the choice is measured ([ADR-017](v2/docs/adr/0017-csv-quality.md)). |
| Missing timestamps | Absent hours or days are counted and reported. |
| Request dates | Dates in a request are inclusive. "2020 to 2025" means 1 January 2020 to 31 December 2025. With no dates, the available coverage is used and the Contexter says so. |

The data-quality checks run once when the catalog is loaded (`step/infrastructure/csv_library.py`).
Their results reach the Contexter, the Data Analyzer (with every measurement), the report and the viewer.

### Known data problems the system does not handle yet

The checks above catch malformed data; on these files they only find duplicate timestamps. A manual audit
found data that is well formed but not a real measurement, and that the current version uses as if it were:

- **Delisted pairs:** 9 Binance pairs keep their last price with zero volume until the end of the file.
  SCUSDT has been frozen since 2022-06-17; the others are DGB, BTS, WAVES, KLAY, XEM, FTM, OMG and MKR.
- **Ticker migrations:** MATICUSDT and RNDRUSDT freeze for days before they end. MATIC continues as
  POLUSDT, and RNDR has no successor in the file.
- **APTUSDT:** zero volume while its price moves, from 2025-04-26 to 2025-05-02.
- **Placeholder zeros in Glassnode:** price-derived metrics before BTC had a price (2010-07-18), futures open
  interest before February 2020, and ETF flows on weekends.

These problems belong to the files, not to a report, so the fix belongs where a file enters the system.
A Sanitizer would run once per file version: Python detects suspect segments, an agent decides whether to
exclude each one, and Python applies the exclusions before the file joins the catalog
([ADR-030](v2/docs/adr/0030-sanitizer.md), proposed). It is not built because the three files are already in
the system and adding files was not part of the brief. Until then, a report on these series and periods can
describe values that are not measurements.

## Logging and tracing

| Where | What |
|---|---|
| `steps` (MongoDB) | One document per step: input, structured output, timing, cost, every Critic review (rating, feedback, attempt) and the error if it failed. The file analysis keeps each sub-step (Swapper, Insighter, every Data Analyzer round) and every measurement the Asker returned. |
| `reports` (MongoDB) | The report as the API serves it: status, steps, data quality, gaps, errors, duration. |
| `monitoring` (MongoDB) | One event per model call (`agent_call_started`, `_completed`, `_failed`) with stage, agent, attempt, model, tokens, cost and duration, plus `run_completed` or `run_failed` with totals ([ADR-018](v2/docs/adr/0018-agent-call-events.md)). |
| `outputs/<run_id>/` | All of the above for one run, as files, with the static viewer. |
| API | `GET /reports/{id}`, `/reports/{id}/events` and `/reports/{id}/usage`. |

The reasoning trace is the agents' structured output, not a hidden chain of thought. Each finding is stored as
observation → observed relationship → interpretation → hypothesis and limits. The trace also holds each
evidence request and its answer, and each Critic verdict with its feedback. The models' internal reasoning
tokens are counted in the monitoring; their content is not exposed by the provider.

## Failures

- **A step that cannot finish:** the model is unavailable, the Critic rejects too many times, or the step
  receives an unusable input. The step is stored as `failed` with its error and publishes `StepFailed`.
- **Unexpected exceptions:** any exception inside a step handler is recorded the same way.
- **The chain stops:** no step reacts to `StepFailed`. The report records the step, is marked `failed` with
  the cause, and its run is written to `outputs/`.
- **Force a failure without spending money:** start the service with `OPENAI_MODEL=does-not-exist`.
- **Known limit:** events live in memory. If the process stops mid-run, that report stays `running`. The
  outbox described in `AGENTS.md` is the fix.

## Architecture

The code follows a minimal DDD, hexagonal layout:

- **Modules:** `text` (accepts the request), `step` (the agents and the steps) and `report` (the report and
  its monitoring). Each module has `domain/`, `application/` (one use case per folder) and
  `infrastructure/` (MongoDB, CSV, agents, files).
- **Communication:** modules talk only through events in `shared/events`.
- **Composition root:** `bootstrap.py` wires everything.
- **Rules and templates:** the rules are in [AGENTS.md](AGENTS.md). The templates for adding a module, use
  case, agent or endpoint are in [docs/architecture-blueprint.md](docs/architecture-blueprint.md).

Tests:

- **Unit tests:** they cover the use cases and event handlers with small fakes, and the domain through them.
- **Integration tests:** they cover each infrastructure class against the real component: MongoDB, pandas
  over real CSV files, the event bus, FastAPI and the file archive. Each test removes everything it creates.
- **End-to-end test:** it runs the whole choreography with a scripted model gateway.

## Beyond the core

| Extra | Why |
|---|---|
| Asynchronous, event-driven generation | A request returns at once, and steps are decoupled. A failure stops the chain at a known point. |
| Web page with report history, per-stage cost and time, and a data explorer | To inspect runs and the data without reading JSON. |
| Cost and token monitoring per model call | To see what each stage costs and where time goes. One Data Analyzer once took 20 minutes ([ADR-026](v2/docs/adr/0026-data-analyzer-cost.md)). |
| Critic flavours with an acceptance threshold per agent | Review criteria that fit each output. |
| Data-quality checks with duplicate sensitivity | To say how much a data problem can move a number, not only that it exists. |
| Critical reports | Reports that interpret and test hypotheses instead of reciting numbers ([ADR-027](v2/docs/adr/0027-critical-reports.md)). |
| Architecture decision records | So every decision can be challenged with its reasons. |

## Next steps: a resilient AWS architecture

1. **Durable events:** replace the in-memory bus with EventBridge, or SNS to one SQS queue per step. Write
   each step and its event in one transaction (the outbox in `AGENTS.md`), so an event is never lost or sent
   without its write. Each queue gets a dead-letter queue.
2. **Step workers:** run each step handler as a worker on ECS Fargate, or as a Lambda for short steps, that
   consumes its queue. Make handlers idempotent by `step_id`, because the current per-report lock only holds
   in one process. Add a `version` field for optimistic concurrency on the report.
3. **Storage:** MongoDB moves to DocumentDB or MongoDB Atlas. The data library and `outputs/` move to S3, with
   versioning. The static viewer is served through CloudFront with signed URLs.
4. **Model calls:** keep keys in Secrets Manager. Set timeouts and per-run budgets, which are pending in
   ADR-026, and limit concurrency per provider. Bedrock is an option behind the existing `AgentGateway` port.
5. **Observability:** send structured logs and the monitoring events to CloudWatch, and traces to X-Ray or
   OpenTelemetry, keyed by `run_id`. Alarm on runs stuck in `running`, on DLQ depth and on cost.
6. **Delivery:** describe the infrastructure with CDK or Terraform, and use a CI pipeline that runs
   `make test` against a disposable MongoDB.

An alternative is AWS Step Functions for orchestration instead of events. It gives visual state, retries and
timeouts for free, but it ties the workflow to one place, which the choreography avoids.

## AI tools used

- **Codex (OpenAI):** wrote the first implementation of v1 and of parts of v2.
- **Claude Code (Anthropic):** helped with the refactoring into hexagonal modules and the event-driven
  choreography, the test suite, the failure handling, the ADRs, `AGENTS.md`/`CLAUDE.md`, the run archive and
  viewer, and this README. The design decisions and reviews were mine.
- **OpenAI Agents SDK with `gpt-4.1-mini`:** the runtime model behind every agent.
