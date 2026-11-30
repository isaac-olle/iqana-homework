# V2 JSON Contracts

This document describes the active contracts built by the adapters. Dates are inclusive and UTC. All model-generated text and API/UI messages are in English.

## 1. Request and catalog

`POST /reports` accepts one report request and answers `202` with `{"id": "<report_id>", "status": "running"}` without waiting for the analysis. The text aggregate trims whitespace and accepts 1–16,000 characters. The client reads `GET /reports/{id}` until `status` is no longer `running` (`completed` or `failed`). Invalid text answers `422` and a missing model configuration `503`.

```json
{"prompt":"Analyze BTC from 2020 through 2025, focusing on futures activity and on-chain indicators."}
```

`CsvLibrary.catalog()` reads the complete data dictionary, every usable CSV's columns and observed date coverage, and records files unavailable to the runtime. Coverage is profiled per column after the same daily normalization used for analysis. The profile also detects invalid timestamps, duplicate timestamps, conflicting duplicate values, missing timestamp intervals, non-numeric cells, infinities, and negative volume or non-positive close prices. Exact duplicate rows are informational. Conflicting duplicates and invalid values are errors because they can make a specific measurement unreliable or cause affected values to be excluded; missing timestamps are warnings because remaining observations remain usable with a coverage caveat. Severity describes data impact, not workflow control: a data-quality error does not stop analysis of unaffected columns/files. When an Asker measurement intersects conflicting duplicates, its optional `duplicate_sensitivity` compares the current last-row policy with an alternate first-row policy; this is a measured sensitivity check, not a guaranteed error bound. The Contexter receives the entire catalog and returns a report `Context`; its `files` are only the initial set of files to scan with Insighters.

The dashboard uses `GET /api/data/catalog` to populate file and column selectors and `GET /api/data/series?file=...&column=...&start=...&end=...` to retrieve one daily series. Both endpoints include relevant `data_quality` notices. Each series response reports coverage for that exact column (first and last non-null dates), so date controls follow the selected metric's actual data coverage rather than another file's range. Hourly Binance inputs are returned as daily values using the same basis as the calculator. The browser caches loaded columns and filters the selected date range locally; it does not download all raw CSVs or all columns at once.

```json
{"market_or_asset":"BTC","interests":["futures activity","on-chain indicators"],"objective":"Analyze BTC from 2020 through 2025","start":"2020-01-01","end":"2025-12-31","files":[{"file":"binance_futures_quote_asset_volume_price_1h_rest_20260116_1234.csv","columns":["BTCUSDT"],"reason":"BTCUSDT futures volume"}],"missing_information":[]}
```

## 2. Per-file Insighter blocks

The FileAnalyzer step launches one `AnalyzeCsvFile` domain service for each Contexter selection, concurrently. Each block performs Swapper → Insighter → Data Analyzer and stores a `FileAnalysis` containing the source name, chunk summaries, discovered insights, verified measurements, analytical findings, missing information, and critic trace. The Data Analyzer receives the complete catalog, not just the selected file. It can ask for deterministic calculations from any catalogued source; its Asker loop has a five-round maximum. The FileAnalyzer step collects these file blocks into one result (file analyses, deduplicated evidence, data quality and consolidated gaps) and publishes it; the Mixer step reacts to it for cross-file synthesis. There is no Planner or report-level Data Analyzer.

Swapper uses selected columns and the requested period. By default it normalizes hourly sources to daily observations and creates standard chunks of 90 rows with 10 rows of overlap, plus finer 30-row chunks with 5 rows of overlap over the latest 25% of observed dates. Each chunk has `granularity` (`standard` or `recent_detail`) and a recency weight. Standard chunk weight follows floor + (1 - floor) × position²; the default floor is 0.15. Recent-detail weights use the chunk end date within the full observed period. Weights prioritize discovery only; they never change measurements.

```json
{"insights":[{"id":"insight_01","column":"BTCUSDT","start":"2024-03-01","end":"2024-05-29","pattern":"increase","observation":"A rise is visible in the chunk summaries.","supporting_chunks":["chunk_0012"]}]}
```

Insighter output is a lead, not verified evidence. The per-file Data Analyzer may request calculations for any catalogued source, whether or not its Insighter ran.

## 3. Per-file Data Analyzer

For every turn, `DataAnalyzerAdapter` receives the original request, validated context, the current file's chunks and Insighter results, **every usable catalog entry**, the entire dictionary, unavailable-file notes, prior verified measurements, prior findings, and known gaps. It does not receive all raw CSV rows. It asks for deterministic measurements through structured requests. Each selected file has its own Analyzer/Asker loop; the Mixer later reconciles and combines their findings.

Example catalog input:

```json
{
  "catalog":[
    {"file":"binance_futures_quote_asset_volume_price_1h_rest_20260116_1234.csv","kind":"volume","description":"Traded volume per contract, in quote currency","columns":["BTCUSDT"],"first":"2020-01-01","last":"2026-01-16"},
    {"file":"btc_glassnode_metrics.csv","kind":"daily","description":"Daily on-chain metrics","columns":["btc_network_value_to_transactions_signal","btc_supply_adjusted_cdd"],"first":"2020-01-01","last":"2025-11-11"}
  ],
  "dictionary":"<full data_dictionary.md text>",
  "unavailable":[]
}
```

The Data Analyzer returns an `AnalysisTurn`: its complete current findings, new evidence requests, and known missing information. It reviews the full catalog for metrics that could explain, contextualize, confirm, or challenge each material Insighter movement, and requests relevant cross-file calculations together—even when the relationship is still a hypothesis. Conclusions must interpret meaningful computed patterns, relate metrics where evidence permits, quantify the support, and distinguish observation, interpretation, and hypothesis. Isolated statistics, aggregation methods, and data-availability notes are not conclusions. Findings use the four analytical layers `observation`, `observed_relationship`, `interpretation`, and `hypothesis_and_limits`, with exact evidence references.

```json
{
  "findings":[],
  "evidence_requests":[
    {"file":"btc_glassnode_metrics.csv","column":"btc_network_value_to_transactions_signal","operation":"mean"},
    {"file":"binance_futures_quote_asset_volume_price_1h_rest_20260116_1234.csv","column":"BTCUSDT","operation":"sum","start":"2024-01-01","end":"2024-12-31"}
  ],
  "missing_information":[]
}
```

Supported operations are `first_last`, `last`, `range`, `mean`, `sum`, and `change_pct`. `last` returns the last available observation and exact `last_day`; for year-end close claims, the Analyzer must request each calendar year separately and use it only if `last_day` is December 31. Requests may omit both dates to cover the report period and available calendar years, or include both inclusive dates. Code rejects unknown files/columns, invalid or out-of-period windows, and unsupported schema values. Each FileAnalysis allows at most five Analyzer→Asker rounds; duplicate requests are not repeated. The Critic reviews every Analyzer turn, while deterministic validation cannot be overridden by the Critic.

## 4. Asker and deterministic measurements

The Asker receives the complete `Catalog` and can resolve requests against any source in it. It checks file and column existence, report-period bounds, and observed source coverage, then delegates calculation to `MetricCalculatorAdapter`, which uses the deterministic `MetricStrategyFactory`. The Asker returns measurement rows tagged with their source file and explicit gaps when the requested range is not fully covered or yields no values.

```json
[
  {"file":"btc_glassnode_metrics.csv","column":"btc_network_value_to_transactions_signal","operation":"mean","window":"2024","valid_days":366,"first_day":"2024-01-01","last_day":"2024-12-31","temporal_basis":{"source_resolution":"1d","reported_resolution":"1d","aggregation":"native daily observation at 00:00 UTC"},"value":80.91},
  {"file":"binance_futures_quote_asset_volume_price_1h_rest_20260116_1234.csv","column":"BTCUSDT","operation":"sum","window":"2024-01-01/2024-12-31","valid_days":366,"first_day":"2024-01-01","last_day":"2024-12-31","temporal_basis":{"source_resolution":"1h","reported_resolution":"1d","aggregation":"sum of 24 hourly candles within each UTC day"},"value":6520000000000.0}
]
```

Binance hourly volume becomes a daily sum of valid hourly candles. Binance hourly price uses the close from the candle opening at 23:00 UTC. Glassnode values are native daily observations. `range` includes dated min/max values. A `null` value means there are no valid observations, not zero.

## 5. Analyzer → Asker loop and Mixer

Each file block runs this loop independently: its Data Analyzer requests evidence → Critic approves a valid retrieval-only turn when no Asker measurements exist → Asker returns calculations or gaps → that Data Analyzer updates its findings. Insighter chunks guide requests but are not cited as verified measurements. The loop stops when the Analyzer has no new requests or reaches the five-round limit. Available evidence remains usable when another source or date range is missing.

The Mixer receives the data `dictionary` that defines every metric, per file only its Data Analyzer findings, the Insighter leads and its gaps (scan chunks, step inputs and review traces are not sent), all Asker evidence (including evidence from files not selected by the Contexter), Insighter scans, and aggregate gaps. It adds cross-source synthesis and returns `Findings`:

```json
{"findings":[{"observation":"...","observed_relationship":"...","interpretation":"...","hypothesis_and_limits":"...","evidence":[{"file":"btc_glassnode_metrics.csv","column":"btc_network_value_to_transactions_signal","operation":"mean","window":"2024"}]}],"missing_information":[]}
```

Code validates each citation against an exact Asker evidence row. Interpret aligned changes as descriptive co-movement, not statistical correlation. The Mixer must preserve distinctions between futures, spot, OTC, and on-chain activity and must not infer causation or migration between channels.

## 6. Reporter and Critic

Reporter receives the request, context, the data `dictionary`, Insighter results, per-file Data Analyzer findings, Asker evidence, Mixer synthesis, and known gaps. It returns `{"text":"..."}` in Markdown, with the sections `## Bottom line`, `## Data at a glance` (one table by year or period, using evidence values and `n/d` where a year has none), `## Reading the data`, `## Hypotheses` and `## Limits`. It may not add unsupported figures or claims, and it does not name internal stages. The page renders this Markdown. The report is meant to stay near 600 words of prose, with at most three hypotheses, and the Mixer returns at most five findings; metrics outside `context.files` are context and take at most a sentence each.

The Mixer explains what each metric measures from the `dictionary` and may discuss participant behavior (entries, exits, accumulation, distribution, leveraged positioning) only as hypotheses inferred from a named proxy. Each hypothesis in `hypothesis_and_limits` gives its supporting measures, the contradicting or absent ones, what would confirm or refute it, and a confidence of low or moderate. It may add at most two well-known dated events labelled `External context (not from the supplied data)`, without figures, never as a citation. The FileAnalyzer step result carries the `dictionary` so the later steps can read it. See ADR-0027.

The shared Critic returns one overall rating (`good`, `acceptable`, or `poor`) and feedback. The calling stage supplies the Critic flavor and its own acceptance threshold. Stages get up to five total attempts; deterministic validation errors trigger a retry and cannot be overridden by the Critic.

## 7. Persistence and response

Report generation is a chain of steps coordinated by events (ADR-0025). `POST /reports` publishes `ReportRequested`; Contexter, FileAnalyzer, Mixer and Reporter each react to the previous step's event, store a `Step` (identified by `step_id`, linked to `report_id`) in the `steps` collection and publish `ContexterCompleted`, `FileAnalysisCompleted`, `MixerCompleted`, `ReporterCompleted` or `StepFailed`. The events live in `shared/events` and extend `Event`, which requires a unique `event_type`. A step that fails stops the chain.

The `report` module keeps the `Report` aggregate in `reports`, updated from those events. Its own state is only `id`, `prompt`, `requested_at`, `status`, `steps`, `data_quality` and `report`; `steps` is an immutable `Steps` value object of typed step records (Contexter, FileAnalyzer, Mixer, Reporter, each with its `step_id`, status, timing, `missing_information` and `agent_errors`). Recording a step twice changes nothing. Everything else the API returns is derived from the steps when the document is written: `file_analyses`, `evidence`, `synthesis`, `missing_information`, `agent_errors` and `total_duration_ms` (from `requested_at` to the last step; `null` while running). `ReporterCompleted` completes the report with its text; any `StepFailed` fails it, and the failed step reports a `workflow_failed` entry in its `agent_errors`. The per-file Swapper, Insighter and Data Analyzer steps live inside the FileAnalyzer step's `file_analyses`. Each `FileAnalysis` is a value object with no UUID or separate persistence lifecycle. Rejected attempts recorded only by monitoring are not copied into `agent_errors` yet.

MongoDB runs locally with `docker compose up -d mongo`. The database has exactly two collections: `reports` stores the report documents and `monitoring` stores append-only events keyed by `run_id`. `shared/domain/agent_call.py` represents one model invocation and owns its start/completed/failed domain events. Reviewable adapters execute through ModelCallRunner and delegate reviews and callback retries to the shared CriticManager port. The report workflow supplies the monitoring adapter, whose Mongo implementation lives in report infrastructure. The runner publishes each invocation's events through that port. The Agents SDK gateway returns normalized output, token usage, elapsed time, and estimated money. Monitoring also records Asker, Swapper, stage completion, and total run completion/failure. Events carry a UTC `timestamp`, elapsed `time_ms`, token counts, and `money_usd` where rates are configured. `GET /reports/{report_id}/events` returns all events for a report and `GET /reports/{report_id}/usage` returns total time, token totals, estimated money, and per-stage aggregates. `GET /reports` also attaches a compact monitoring summary to each history item so the UI can show cost and duration without one request per report.

When a step ends the run (`Report.record` returns `true`), `RecordStep` logs `run_completed` or `run_failed` and passes the report to the `RunArchive` port (ADR-0029). `FileRunArchive` writes `outputs/<run_id>/` (`IQANA_OUTPUTS` changes the folder): `report.md` (the report text, or a failure summary with each stage's error and the gaps), `run.json` (`{"report": <the document GET /reports/{id} serves>, "monitoring": {"events": <GET /reports/{id}/events>, "usage": <GET /reports/{id}/usage>}}`) and `viewer.html` (a static page with `run.json` embedded). MongoDB stays the source of truth.

Token usage and timing are collected from the Agents SDK. The SDK does not attach dollar prices to usage, so estimated money requires `OPENAI_MODEL_PRICING`, a JSON map of model names to `input_per_million_usd`, optional `cached_input_per_million_usd`, and `output_per_million_usd`. In `.env`, wrap this JSON value in single quotes so dotenv preserves its JSON double quotes. The v2 `.env.example` provides current GPT-6 Luna Standard rates as an editable example. Historical calls with saved token counts can be estimated at query time from the configured rates; a missing model rate leaves `money_usd` null. Displayed costs are estimates, not provider invoice totals.

### Reviewed agent execution and retries

Reviewable adapters expose execute(request, run_id, agent_name, flavour,
acceptance_threshold). Their injected call_runner executes model calls and their
injected critic_manager reviews the result. The adapter supplies a callback that
accepts CriticStepResult, rebuilds model input and returns a fresh candidate after
calling call_runner again. Markdown retry inputs contain previous_result and
revision; the first input omits previous_result and uses an empty revision.

CriticManager uses an internal auxiliar_step_id per adapter execution to count
retries independently of the report run_id. It allows four retries by default
(five total model calls), then raises ReviewFailed. The counter is removed on
success, exhaustion, exceptions and cancellation. TODO(refactor): replace this
auxiliary identifier with the future step execution identity. It is not a new
public report field.

The Critic returns AgentExecution[CriticStepResult]. CriticStepResult lives in
shared and extends report's StepResult through an explicitly accepted import.
It contains kind=critic, status, timestamps, duration_ms, cost_usd, error, file,
critic_steps and agent_errors, plus attempt, approved, rating,
acceptance_threshold and feedback. A rejected candidate is a completed review
with approved=false. CriticManager retains the returned step unchanged.
The model transport still returns Review (rating/feedback); the Critic adapter
supplies execution metadata and applies the caller's acceptance threshold.

ReportReviewer serializes the original typed request as Critic inputs. Contexter
inputs contain prompt/library; Insighter inputs contain study/chunks; Analyzer
inputs retain study/catalog/insights and measurement fields; Mixer inputs are the compact view built by `mixer_inputs` (every verified measurement appears once in `evidence`); Reporter inputs contain evidence/synthesis/missing_information, and both carry the `dictionary`.
Catalog sources are keyed by filename. Insighter accepts acceptable; other stages
require good. ContexterAdapter retains contextualize(prompt, run_id) as its
workflow entry point, which calls its own reviewed execute method.
