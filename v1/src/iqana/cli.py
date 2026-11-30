"""Single entry point of the project (CLI) and composition root.

`build_analyze` is the only place where adapters are created and
dependencies are injected. `main` receives the already built use case (or builds
it), so tests can inject one with fakes.

LLM provider (environment variables):
  IQANA_LLM       mock (default) | openai
  OPENAI_API_KEY  OpenAI API key (only with IQANA_LLM=openai)
  OPENAI_MODEL    model to use (only with IQANA_LLM=openai)
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
from pathlib import Path

from iqana.modules.dataset.application.analyze import Analyze, AnalyzeInput
from iqana.modules.dataset.application.analyze.contexter import Contexter
from iqana.modules.dataset.infrastructure.agents.master_agent_adapter import LLMMasterAgentAdapter
from iqana.modules.dataset.infrastructure.agents.pattern_agent_adapter import LLMPatternAgentAdapter
from iqana.shared.application.ports import AgentGateway
from iqana.modules.dataset.domain.errors import (
    AgentOutputError,
    ContextError,
    DatasetFormatError,
    DatasetNotFoundError,
    LLMError,
)
from iqana.modules.dataset.infrastructure.csv_candle_loader import CsvCandleLoader
from iqana.modules.dataset.infrastructure.csv_dataset_profiler import CsvDatasetProfiler
from iqana.modules.dataset.infrastructure.local_file_checker import LocalFileChecker
from iqana.shared.infrastructure.mock_agent_gateway import MockAgentGateway
from iqana.shared.infrastructure.agents_sdk_gateway import AgentsSDKGateway
from iqana.modules.dataset.infrastructure.agents.planner_adapter import LLMPlannerAdapter
from iqana.modules.dataset.infrastructure.metrics.metric_calculator import MetricCalculatorAdapter
from iqana.modules.dataset.infrastructure.agents.data_analyst_adapter import LLMDataAnalystAdapter
from iqana.modules.dataset.infrastructure.agents.insight_generator_adapter import LLMInsightGeneratorAdapter
from iqana.modules.dataset.infrastructure.report_writer import MarkdownReportWriter
from iqana.modules.dataset.infrastructure.agents.reporter_adapter import LLMReporterAdapter
from iqana.modules.dataset.infrastructure.agents.critic_adapter import LLMCriticAdapter
from iqana.modules.dataset.infrastructure.run_logger import JsonlRunLogger
from iqana.shared.infrastructure.event_bus import InMemoryEventBus

EXIT_OK = 0
EXIT_INVALID_INPUT = 2
EXIT_LLM_ERROR = 3


def build_llm() -> AgentGateway:
    provider = os.environ.get("IQANA_LLM", "mock")
    if provider == "mock":
        return MockAgentGateway()
    if provider == "openai":
        api_key = os.environ.get("OPENAI_API_KEY")
        model = os.environ.get("OPENAI_MODEL")
        if not api_key:
            raise LLMError("missing environment variable OPENAI_API_KEY")
        if not model:
            raise LLMError("missing environment variable OPENAI_MODEL")
        return AgentsSDKGateway(api_key=api_key, model=model)
    raise LLMError(f"unknown LLM provider: {provider!r} (use 'mock' or 'openai')")


def build_analyze(file: Path | None = None) -> Analyze:
    """Composition root: adapters → agents → service → use case."""
    llm = build_llm()
    glassnode = file is not None and file.name == "btc_glassnode_metrics.csv"
    loader = CsvCandleLoader(
        column="btc_mvrv_z_score" if glassnode else "BTCUSDT",
        timestamp_column="timestamp" if glassnode else "Timestamp",
        timestamp_format=None if glassnode else "%Y-%m-%d %H:%M:%S",
    )
    contexter = Contexter(
        loader=loader,
        patterns=LLMPatternAgentAdapter(llm),
        master=LLMMasterAgentAdapter(llm),
        chunk_size=600,
        document_profiler=CsvDatasetProfiler(),
    )
    logger = JsonlRunLogger()
    event_bus = InMemoryEventBus()
    event_bus.subscribe(logger.handle)
    return Analyze(
        files=LocalFileChecker(),
        contexter=contexter,
        planner=LLMPlannerAdapter(llm),
        metric_calculator=MetricCalculatorAdapter(loader),
        logger=logger,
        event_bus=event_bus,
        data_analyst=LLMDataAnalystAdapter(llm),
        insight_generator=LLMInsightGeneratorAdapter(llm),
        reporter=LLMReporterAdapter(llm),
        report_writer=MarkdownReportWriter(),
        critic=LLMCriticAdapter(llm, event_bus=event_bus),
    )


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="iqana", description="Multi-agent research workflow.")
    sub = parser.add_subparsers(dest="command", required=True)

    analyze = sub.add_parser("analyze", help="Analyze a data file.")
    analyze.add_argument("file", type=Path, help="Path to the CSV file to read.")
    return parser


def cmd_analyze(file: Path, analyze: Analyze) -> int:
    started = time.perf_counter()
    try:
        if file.name == "btc_glassnode_metrics.csv":
            input_data = AnalyzeInput(
                file=file,
                series_type="on_chain",
                dataset_description="Daily Bitcoin on-chain, market and derivatives metrics from Glassnode.",
                timestamp_column="timestamp",
                timestamp_format=None,
                context_anchor_column="btc_mvrv_z_score",
            )
        else:
            input_data = AnalyzeInput(file=file)
        out = analyze.execute(input_data)
    except (DatasetNotFoundError, DatasetFormatError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return EXIT_INVALID_INPUT
    except (LLMError, AgentOutputError, ContextError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return EXIT_LLM_ERROR
    elapsed = time.perf_counter() - started

    ds, ctx = out.dataset, out.context
    print(f"run_id : {out.run_id}")
    print(f"log    : outputs/{out.run_id}/run.jsonl")
    print(f"dataset: {ds.name} ({ds.path})")
    if ctx.dataset_understanding:
        print(f"about  : {ctx.dataset_understanding}")
    if ctx.report_objective:
        print(f"objective: {ctx.report_objective}")
    if ctx.analysis_goal:
        print(f"goal   : {ctx.analysis_goal}")
    for question in ctx.research_questions:
        print(f"question: {question}")
    print(f"regime : {ctx.current_regime}")
    for observation in ctx.observations:
        value = f" {observation.value:g}" if observation.value is not None else ""
        print(f"observation: {observation.kind}{value} ({observation.confidence})")
    print(f"summary: {ctx.summary}")
    for level in ctx.key_levels:
        print(f"level  : {level.type} {level.price:g} (in {level.seen_in_chunks} chunks, {level.confidence})")
    if ctx.gaps:
        print(f"gaps   : {', '.join(ctx.gaps)}")
    if out.plan:
        print(
            f"plan   : {len(out.plan.questions)} questions; "
            f"metrics={', '.join(out.plan.metrics) or 'none'}"
        )
        print("planner_json:")
        print(
            json.dumps(
                {
                    "questions": list(out.plan.questions),
                    "assets": list(out.plan.assets),
                    "metrics": list(out.plan.metrics),
                    "windows": list(out.plan.windows),
                    "justification": out.plan.justification,
                    "not_covered": list(out.plan.not_covered),
                },
                ensure_ascii=False,
                indent=2,
            )
        )
    if out.metrics:
        available = sum(item.available for item in out.metrics.values)
        print(f"metrics: {available}/{len(out.metrics.values)} values available")
        print("metrics_json:")
        print(
            json.dumps(
                {
                    "values": [
                        {
                            "metric": item.metric,
                            "asset": item.asset,
                            "window": item.window,
                            "value": item.value,
                            "available": item.available,
                            "reason": item.reason,
                            "as_of": item.as_of,
                            "observations": item.observations,
                        }
                        for item in out.metrics.values
                    ],
                    "warnings": list(out.metrics.warnings),
                },
                ensure_ascii=False,
                indent=2,
            )
        )
        for warning in out.metrics.warnings:
            print(f"metric-warning: {warning}")
    if out.analysis:
        print("data_analysis_json:")
        print(
            json.dumps(
                {
                    "next_candle_prediction": out.analysis.next_candle_prediction,
                    "buy": out.analysis.buy,
                    "confidence": out.analysis.confidence,
                    "summary": out.analysis.summary,
                    "evidence": [evidence.__dict__ for evidence in out.analysis.evidence],
                    "risks": list(out.analysis.risks),
                    "conditions": list(out.analysis.conditions),
                },
                ensure_ascii=False,
                indent=2,
            )
        )
    if out.insights:
        print("insights_json:")
        print(
            json.dumps(
                {
                    "headline": out.insights.headline,
                    "insights": [
                        {
                            "title": item.title,
                            "statement": item.statement,
                            "evidence": [evidence.__dict__ for evidence in item.evidence],
                        }
                        for item in out.insights.insights
                    ],
                    "signal_explanation": out.insights.signal_explanation,
                    "contradictions": list(out.insights.contradictions),
                    "risks": list(out.insights.risks),
                    "conditions_to_reconsider": list(out.insights.conditions_to_reconsider),
                    "follow_up_questions": list(out.insights.follow_up_questions),
                },
                ensure_ascii=False,
                indent=2,
            )
        )
    if out.report:
        print(f"report : outputs/{out.run_id}/informe.md")
    for review in out.critic_reviews:
        print(f"critic  : {review.stage} {'accepted' if review.accepted else 'rejected'}")
    if ctx.caveats:
        print(f"caveats: {ctx.caveats}")
    if ctx.gaps:
        print(f"gaps   : {', '.join(ctx.gaps)}")
    print(f"time   : {elapsed:.2f} s")
    return EXIT_OK


def main(argv: list[str] | None = None, analyze: Analyze | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.command == "analyze":
        try:
            analyze = analyze or build_analyze(args.file)
        except LLMError as exc:
            print(f"error: {exc}", file=sys.stderr)
            return EXIT_LLM_ERROR
        return cmd_analyze(args.file, analyze)
    return EXIT_INVALID_INPUT
