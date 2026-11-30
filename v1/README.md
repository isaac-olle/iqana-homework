# Iqana — multi-agent market research workflow

Iqana analyzes the supplied Binance futures and Glassnode CSV datasets and
produces structured research reports. It does not place orders or connect to an
exchange. Signals, when applicable to the selected report objective, are
research outputs and not financial advice.

## Requirements

- Python 3.10 or later
- [`uv`](https://docs.astral.sh/uv/) for setup and the `make` commands
- Node.js and npm only if you want to run the web interface

## Install and run the CLI

From the repository root:

```bash
make setup
make test
make btc-futures
```

`make setup` installs the Python dependencies. `make test` runs the test suite.
`make btc-futures` analyzes the supplied BTCUSDT close-price dataset. To choose
another input file:

```bash
make run DATA="Iqana_Software_Engineer_Take-Home/data/btc_glassnode_metrics.csv"
```

Runs use the mock LLM provider by default, so the CLI works without network
access or an API key. Reports and workflow logs are written under
`outputs/<run_id>/`.

## Run the web interface

Install frontend dependencies once:

```bash
make frontend-install
```

Start the backend and frontend in **separate terminals**, both from the
repository root. In terminal 1:

```bash
make api
```

In terminal 2:

```bash
make frontend
```

Open <http://localhost:5173>. The API runs at <http://localhost:8000>. The UI
supports report creation, pipeline events and paginated report history.

## Dataset support and limits

| Dataset | What the workflow analyzes | Conclusions it can support |
|---|---|---|
| Binance BTCUSDT close price | Hourly close prices, reduced to the last available close each day. | Historical price trends, reversals, returns and volatility. A next-candle direction or trading signal is included only when the report objective explicitly calls for it and the data supports it. The file has no OHLC highs/lows. |
| Binance BTCUSDT quote volume | The last hourly quote-volume observation available each day. This is a sample, **not the day's total volume**. | Sampled activity changes, spikes, contractions and activity risk. Volume alone does not establish price direction or price risk. |
| Glassnode BTC metrics | The profiler catalogs numeric columns and their coverage. The contexter uses MVRV Z-score as a pattern-context anchor; the planner selects from documented metric definitions with sufficient coverage. | On-chain valuation, profitability, holder behavior, sentiment, flows and derivatives, only when the relevant documented columns are present and sufficiently covered. These metrics do not automatically imply a buy/sell signal or next-candle direction. |

The Glassnode file has 79 numeric columns, but not every column is selectable:
the current metric registry includes documented fields with at least 50%
coverage and offers `latest`, `mean_30d` and `change_30d` calculations. Unknown
columns remain visible in the profile but are excluded from metric planning.
`btc_price` is contextual reference data; it is not treated as an on-chain
metric.

General assumptions:

- All timestamps are UTC. Binance timestamps are hourly candle open times.
- Empty cells mean unavailable data, not zero; the workflow does not impute
  missing observations by default.
- The supplied files are static snapshots, not live feeds.
- Risk assessments describe the selected data scope; they are not calibrated
  probabilities or forecasts.

See [`Iqana_Software_Engineer_Take-Home/data_dictionary.md`](Iqana_Software_Engineer_Take-Home/data_dictionary.md)
for source column definitions and units.

## Workflow

```text
CSV → contexter → planner → deterministic metric calculator
       ↓                         ↓
  market context           data analyst → insight generator
                                      ↓
                         critic reviews applicable stages
                                      ↓
                              reporter → report
```

The contexter identifies what the file represents, its coverage and the
objective the data can answer. The planner selects registered metrics and
windows. Python calculates the values; the data analyst interprets them, the
insight generator synthesizes findings, the critic reviews applicable stages,
and the reporter writes the final report. The orchestrator owns the stage
order and bounded critic retries. The analyst may request one bounded
metric-planning drill-down.

## Outputs and events

Completed reports are stored under `outputs/<run_id>/`:

- `informe.md` — structured report;
- `matriu.json` — calculated metric values and availability warnings;
- `run.jsonl` — structured stage, metric, critic and report events;
- `visor.html` — static report viewer.

The API returns report details and the meaningful pipeline events together.
The history view paginates report runs. Failed runs retain their workflow log
for inspection; a final report is produced only when the workflow reaches the
reporter successfully.

## LLM configuration

The default provider is deterministic mock mode. To use the OpenAI Agents SDK,
create a local `.env` file in the repository root with:

```dotenv
IQANA_LLM=openai
OPENAI_API_KEY=your-key
OPENAI_MODEL=your-model
```

Then start the CLI or API as usual. Keep `.env` private and do not commit API
keys. The provider is isolated behind an application port and can be replaced
for tests or another deployment.

## Architecture, tests and next steps

Tests follow the DDD layers under [`tests/`](tests/): domain, application,
infrastructure and integration. Run them with:

```bash
make test
```

[`DISSENY.md`](DISSENY.md) documents the agent responsibilities, architecture
decisions, failure scenarios and an AWS migration path using S3, Step
Functions, Fargate or Lambda, SQS/DLQ, DynamoDB, CloudWatch and IaC. The
original brief and datasets are in
[`Iqana_Software_Engineer_Take-Home/`](Iqana_Software_Engineer_Take-Home/).

## AI tools used

- **OpenAI Agents SDK:** invokes configured LLM-backed agents when
  `IQANA_LLM=openai`.
- **OpenAI model provider:** produces structured agent outputs when configured.
- **Mock agent gateway:** deterministic local runs and automated tests without
  network calls.
