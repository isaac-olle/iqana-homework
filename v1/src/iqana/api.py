"""FastAPI composition root for the Iqana demo UI."""

from __future__ import annotations

from pathlib import Path
from datetime import date
import json
from fastapi import BackgroundTasks

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import PlainTextResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from iqana.cli import build_llm
from iqana.modules.dataset.application.analyze import Analyze, AnalyzeInput
from iqana.modules.dataset.application.get import GetAnalysis
from iqana.modules.dataset.application.analyze.contexter import Contexter
from iqana.modules.dataset.infrastructure.agents.master_agent_adapter import LLMMasterAgentAdapter
from iqana.modules.dataset.infrastructure.agents.pattern_agent_adapter import LLMPatternAgentAdapter
from iqana.modules.dataset.infrastructure.agents.critic_adapter import LLMCriticAdapter
from iqana.modules.dataset.infrastructure.csv_candle_loader import CsvCandleLoader
from iqana.modules.dataset.infrastructure.csv_dataset_profiler import CsvDatasetProfiler
from iqana.modules.dataset.infrastructure.agents.data_analyst_adapter import LLMDataAnalystAdapter
from iqana.modules.dataset.infrastructure.agents.insight_generator_adapter import LLMInsightGeneratorAdapter
from iqana.modules.dataset.infrastructure.local_file_checker import LocalFileChecker
from iqana.modules.dataset.infrastructure.metrics.metric_calculator import MetricCalculatorAdapter
from iqana.modules.dataset.infrastructure.agents.planner_adapter import LLMPlannerAdapter
from iqana.modules.dataset.infrastructure.report_writer import MarkdownReportWriter
from iqana.modules.dataset.infrastructure.agents.reporter_adapter import LLMReporterAdapter
from iqana.modules.dataset.infrastructure.run_logger import JsonlRunLogger
from iqana.modules.dataset.infrastructure.analysis_reader import FileAnalysisReader
from iqana.shared.infrastructure.event_bus import InMemoryEventBus

ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = ROOT / "Iqana_Software_Engineer_Take-Home" / "data"
OUTPUT_DIR = ROOT / "outputs"
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

DATASETS = {
    "binance_close": {
        "name": "BTCUSDT hourly close price",
        "description": "Hourly closing price of the BTCUSDT futures contract.",
        "file": "binance_futures_close_price_1h_rest_20260116_1234.csv",
        "column": "BTCUSDT",
        "asset": "BTCUSDT",
        "series_type": "price",
        "timestamp_column": "Timestamp",
        "timestamp_format": "%Y-%m-%d %H:%M:%S",
    },
    "binance_volume": {
        "name": "BTCUSDT hourly quote volume",
        "description": "Hourly traded quote volume for the BTCUSDT futures contract, quoted in USDT. The current loader samples the last hourly value in each day; it does not calculate daily total volume.",
        "file": "binance_futures_quote_asset_volume_price_1h_rest_20260116_1234.csv",
        "column": "BTCUSDT",
        "asset": "BTCUSDT",
        "series_type": "quote_volume",
        "timestamp_column": "Timestamp",
        "timestamp_format": "%Y-%m-%d %H:%M:%S",
    },
    "glassnode": {
        "name": "Glassnode BTC metrics",
        "description": "Daily Bitcoin on-chain, market and derivatives metrics from Glassnode (79 numeric columns).",
        "file": "btc_glassnode_metrics.csv",
        "column": "btc_mvrv_z_score",
        "asset": "BTCUSDT",
        "series_type": "on_chain",
        "timestamp_column": "timestamp",
        "timestamp_format": None,
    },
}


class GenerateRequest(BaseModel):
    dataset_ids: list[str]


class RunRequest(BaseModel):
    dataset_id: str
    start_date: date | None = None
    end_date: date | None = None
    criticism: bool = True


app = FastAPI(title="Iqana API", version="0.1.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_methods=["*"],
    allow_headers=["*"],
)
app.mount("/outputs", StaticFiles(directory=OUTPUT_DIR), name="outputs")
get_analysis = GetAnalysis(FileAnalysisReader(OUTPUT_DIR, DATA_DIR))


def build_analyze_for(dataset_id: str, start_date: date | None = None, end_date: date | None = None) -> Analyze:
    spec = DATASETS[dataset_id]
    loader = CsvCandleLoader(
        column=spec["column"],
        timestamp_column=spec["timestamp_column"],
        timestamp_format=spec["timestamp_format"],
        start_date=start_date,
        end_date=end_date,
    )
    llm = build_llm()
    # Production-sized fragments halve the number of pattern calls for the
    # challenge datasets while keeping the default smaller for unit tests.
    contexter = Contexter(loader, LLMPatternAgentAdapter(llm), LLMMasterAgentAdapter(llm), chunk_size=600, document_profiler=CsvDatasetProfiler())
    logger = JsonlRunLogger(OUTPUT_DIR)
    event_bus = InMemoryEventBus()
    event_bus.subscribe(logger.handle)
    return Analyze(
        files=LocalFileChecker(),
        contexter=contexter,
        planner=LLMPlannerAdapter(llm),
        metric_calculator=MetricCalculatorAdapter(loader),
        data_analyst=LLMDataAnalystAdapter(llm),
        insight_generator=LLMInsightGeneratorAdapter(llm),
        reporter=LLMReporterAdapter(llm),
        report_writer=MarkdownReportWriter(OUTPUT_DIR),
        logger=logger,
        event_bus=event_bus,
        critic=LLMCriticAdapter(llm, event_bus=event_bus),
    )


def run_analysis(run_id: str, request: RunRequest) -> None:
    spec = DATASETS[request.dataset_id]
    try:
        build_analyze_for(request.dataset_id, request.start_date, request.end_date).execute(
            AnalyzeInput(
                DATA_DIR / spec["file"],
                asset=spec["asset"],
                series_type=spec["series_type"],
                dataset_description=spec["description"],
                timestamp_column=spec["timestamp_column"],
                timestamp_format=spec["timestamp_format"],
                analysis_columns=tuple(spec.get("analysis_columns", ())),
                context_anchor_column=spec["column"],
                start_date=request.start_date,
                end_date=request.end_date,
                criticism=request.criticism,
            ),
            run_id=run_id,
        )
    except Exception as exc:
        JsonlRunLogger(OUTPUT_DIR).log(run_id, "analysis_failed", error=str(exc))
@app.get("/api/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/api/datasets")
def datasets() -> list[dict[str, str]]:
    return [{"id": key, "name": value["name"], "description": value["description"], "file": value["file"]} for key, value in DATASETS.items()]


@app.get("/api/datasets/{dataset_id}/range")
def dataset_range(dataset_id: str) -> dict[str, object]:
    if dataset_id not in DATASETS:
        raise HTTPException(status_code=404, detail=f"Unknown dataset: {dataset_id}")
    spec = DATASETS[dataset_id]
    candles = CsvCandleLoader(
        column=spec["column"],
        timestamp_column=spec["timestamp_column"],
        timestamp_format=spec["timestamp_format"],
    ).load(DATA_DIR / spec["file"])
    if not candles:
        raise HTTPException(status_code=404, detail="Dataset has no candles")
    return {"dataset_id": dataset_id, "start_date": candles[0].day.isoformat(), "end_date": candles[-1].day.isoformat(), "count": len(candles)}


@app.post("/api/runs/{run_id}", status_code=202)
def start_run(run_id: str, request: RunRequest, background_tasks: BackgroundTasks) -> dict[str, object]:
    if request.dataset_id not in DATASETS:
        raise HTTPException(status_code=400, detail=f"Unknown dataset: {request.dataset_id}")
    if request.start_date and request.end_date and request.start_date > request.end_date:
        raise HTTPException(status_code=400, detail="start_date must be before end_date")
    spec = DATASETS[request.dataset_id]
    candles = CsvCandleLoader(
        column=spec["column"],
        timestamp_column=spec["timestamp_column"],
        timestamp_format=spec["timestamp_format"],
    ).load(DATA_DIR / spec["file"])
    available_start, available_end = candles[0].day, candles[-1].day
    if request.start_date and request.start_date < available_start:
        raise HTTPException(status_code=400, detail=f"start_date must be on or after {available_start.isoformat()}")
    if request.end_date and request.end_date > available_end:
        raise HTTPException(status_code=400, detail=f"end_date must be on or before {available_end.isoformat()}")
    background_tasks.add_task(run_analysis, run_id, request)
    return {"run_id": run_id, "status": "started"}


@app.get("/api/runs/{run_id}/events")
def run_events(run_id: str) -> list[dict[str, object]]:
    try:
        return get_analysis.detail(run_id)["events"]  # type: ignore[return-value]
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@app.post("/api/runs")
def generate_runs(request: GenerateRequest) -> dict[str, object]:
    unknown = [item for item in request.dataset_ids if item not in DATASETS]
    if unknown:
        raise HTTPException(status_code=400, detail=f"Unknown datasets: {unknown}")
    results: list[dict[str, object]] = []
    for dataset_id in request.dataset_ids:
        try:
            output = build_analyze_for(dataset_id).execute(
                AnalyzeInput(
                    DATA_DIR / DATASETS[dataset_id]["file"],
                    asset=DATASETS[dataset_id]["asset"],
                    series_type=DATASETS[dataset_id]["series_type"],
                    dataset_description=DATASETS[dataset_id]["description"],
                    timestamp_column=DATASETS[dataset_id]["timestamp_column"],
                    timestamp_format=DATASETS[dataset_id]["timestamp_format"],
                    analysis_columns=tuple(DATASETS[dataset_id].get("analysis_columns", ())),
                    context_anchor_column=DATASETS[dataset_id]["column"],
                )
            )
            results.append({"dataset_id": dataset_id, "run_id": output.run_id, "status": "completed", "duration_seconds": output.duration_seconds})
        except Exception as exc:  # API boundary: return a per-dataset failure.
            results.append({"dataset_id": dataset_id, "status": "failed", "error": str(exc)})
    return {"results": results}


@app.get("/api/runs")
def runs() -> list[dict[str, object]]:
    return get_analysis.list()


@app.get("/api/runs/{run_id}/detail")
def run_detail(run_id: str) -> dict[str, object]:
    try:
        return get_analysis.detail(run_id)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@app.get("/api/runs/{run_id}/report", response_class=PlainTextResponse)
def report(run_id: str) -> str:
    try:
        return get_analysis.report(run_id)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
