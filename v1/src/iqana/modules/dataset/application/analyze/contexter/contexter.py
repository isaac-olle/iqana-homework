"""Application service: build the market context of a dataset.

Flow: load the daily candles → split them into chunks → one pattern
agent per chunk, in parallel → the master agent merges the reports.
If a chunk fails, it is logged and the master receives the list of gaps.
"""

from __future__ import annotations

import logging
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from typing import Sequence
from dataclasses import replace

from iqana.modules.dataset.application.analyze.ports import (
    CandleLoader,
    ContextSynthesizer,
    DatasetProfiler,
    PatternAnalyzer,
)
from iqana.modules.dataset.domain.candle import Candle
from iqana.modules.dataset.domain.chunking import chunk
from iqana.modules.dataset.domain.dataset import Dataset
from iqana.modules.dataset.domain.errors import AgentOutputError, ContextError, LLMError
from iqana.modules.dataset.domain.market import MarketContext, PatternReport, ReviewResult

CHUNK_SIZE = 300
CHUNK_OVERLAP = 30
MAX_WORKERS = 4  # simultaneous LLM calls (provider rate limit)

logger = logging.getLogger(__name__)


class Contexter:
    def __init__(
        self,
        loader: CandleLoader,
        patterns: PatternAnalyzer,
        master: ContextSynthesizer,
        workers: int = MAX_WORKERS,
        chunk_size: int = CHUNK_SIZE,
        chunk_overlap: int = CHUNK_OVERLAP,
        document_profiler: DatasetProfiler | None = None,
    ) -> None:
        self._loader = loader
        self._patterns = patterns
        self._master = master
        self._workers = workers
        self._chunk_size = chunk_size
        self._chunk_overlap = chunk_overlap
        self._document_profiler = document_profiler
    def build(self, dataset: Dataset, feedback: ReviewResult | None = None) -> MarketContext:
        candles = self._loader.load(dataset.path)
        if not candles:
            raise ContextError("the dataset has no candles")
        objective_guidance = {
            "price": "A single price series supports historical trend, reversal, drawdown and volatility analysis. Do not make a next-candle forecast unless the report objective explicitly requests one and the evidence supports it.",
            "quote_volume": "A single quote-volume series supports activity analysis, not price direction. The daily sample is not daily total volume.",
            "on_chain": "Inspect the documented numeric columns and their coverage. Select a useful on-chain market-state objective from the evidence that is actually available; do not assume every category is represented.",
        }.get(dataset.series_type, "Describe only conclusions supported by the available columns and their documented meanings.")
        document_profile = self._document_profiler.profile(dataset) if self._document_profiler else {}
        dataset_profile = {
            "file_name": dataset.name,
            "description": dataset.description or "No source description supplied; infer semantics conservatively from the series type and observed values.",
            "asset": dataset.asset,
            "series_type": dataset.series_type,
            "context_anchor_column": dataset.context_anchor_column or dataset.asset,
            "market_risk_scope": {
                "price": "price",
                "quote_volume": "activity",
                "on_chain": "on_chain",
            }.get(dataset.series_type, "dataset_behavior"),
            "resolution_after_loading": "daily observations; intraday input is reduced to the last value observed in each day",
            "observed_start": str(candles[0].day),
            "observed_end": str(candles[-1].day),
            "observation_count": len(candles),
            "objective_guidance": objective_guidance,
            "document_profile": document_profile,
        }
        pattern_profile = {key: value for key, value in dataset_profile.items() if key != "document_profile"}
        chunks = chunk(candles, self._chunk_size, self._chunk_overlap)

        with ThreadPoolExecutor(max_workers=self._workers) as pool:
            results = list(
                pool.map(
                    lambda part: self._analyze(part, dataset.series_type, pattern_profile),
                    chunks,
                )
            )

        reports = [r for r in results if r is not None]
        gaps = self._merge_gaps([f"{c[0].day} to {c[-1].day}" for c, r in zip(chunks, results) if r is None])
        if not reports:
            raise ContextError("no chunk could be analyzed")
        context = self._master.run(
            reports, candles[-1], gaps, feedback=feedback, dataset_profile=dataset_profile
        )
        return replace(
            context,
            asset=dataset.asset,
            series_type=dataset.series_type,
            input_profile=dataset_profile,
            report_objective=context.analysis_goal,
        )

    @staticmethod
    def _merge_gaps(raw_gaps: list[str]) -> list[str]:
        intervals = []
        for raw in raw_gaps:
            start_text, end_text = raw.split(" to ", 1)
            intervals.append((date.fromisoformat(start_text), date.fromisoformat(end_text)))
        merged: list[tuple[date, date]] = []
        for start, end in sorted(intervals):
            if merged and start <= merged[-1][1] + timedelta(days=1):
                merged[-1] = (merged[-1][0], max(merged[-1][1], end))
            else:
                merged.append((start, end))
        return [f"{start} to {end}" for start, end in merged]

    def _analyze(
        self,
        part: Sequence[Candle],
        series_type: str = "price",
        dataset_profile: dict[str, object] | None = None,
    ) -> PatternReport | None:
        try:
            return self._patterns.run(part, series_type=series_type, dataset_profile=dataset_profile)
        except (LLMError, AgentOutputError) as exc:
            logger.warning("chunk %s to %s not analyzed: %s", part[0].day, part[-1].day, exc)
            return None
