import unittest
from datetime import date

import pandas as pd

from iqana.modules.step.domain.file_analysis_inputs import DataAnalysisStudy, FileStudy
from iqana.modules.step.infrastructure.agents.file_analysis.data_analyzer_adapter import DataAnalyzerAdapter
from iqana.modules.step.infrastructure.swapper import CsvSwapper, summarize_chunks
from iqana.shared.infrastructure.agents_sdk_gateway import model_pricing
from iqana.shared.ports.sources import Catalog, Context, Selection, Source


class SwapperAndAdapterTest(unittest.TestCase):
    def test_summarize_chunks_applies_recency_weights_and_summary_values(self):
        frame = pd.DataFrame({"metric": [1, 2, 3, 4, 5, 6]},
                             index=pd.date_range("2024-01-01", periods=6, freq="D", tz="UTC"))
        chunks = summarize_chunks(frame, chunk_rows=3, overlap_rows=0, recency_floor=.2)
        self.assertEqual(len(chunks), 2)
        self.assertLess(chunks[0].recency_weight, chunks[1].recency_weight)
        self.assertEqual(chunks[-1].columns["metric"].change_pct, 50)
        detailed = summarize_chunks(frame, chunk_rows=2, overlap_rows=0,
                                    granularity="recent_detail", recency_floor=.2)
        self.assertAlmostEqual(detailed[-1].recency_weight, 1)

    def test_swapper_rejects_invalid_chunk_configuration(self):
        with self.assertRaisesRegex(ValueError, "chunk_rows"):
            CsvSwapper(__import__("pathlib").Path("."), chunk_rows=5, overlap_rows=5)
        with self.assertRaisesRegex(ValueError, "recency_floor"):
            CsvSwapper(__import__("pathlib").Path("."), recency_floor=1)

    def test_data_analyzer_adapter_exposes_full_catalog_and_file_context(self):
        start, end = date(2024, 1, 1), date(2024, 1, 3)
        chosen = Source("chosen.csv", "daily", "chosen", ("x",), start, end)
        unselected = Source("unselected.csv", "daily", "also relevant", ("y",), start, end)
        context = Context(market_or_asset="BTC", interests=["x"], objective="Analyze BTC",
                          start=start, end=end,
                          files=[Selection(file="chosen.csv", columns=["x"], reason="chosen")],
                          missing_information=[])
        study = FileStudy(context.files[0], chosen, context, "dictionary")
        request = DataAnalysisStudy("original request", context, study, [],
                                    {"insights": []},
                                    Catalog("dictionary", {"chosen.csv": chosen,
                                                            "unselected.csv": unselected}, []),
                                    [], [], [])
        payload = DataAnalyzerAdapter(None, None, None).build_input(request)
        self.assertEqual(payload["prompt"], "original request")
        self.assertEqual({source["file"] for source in payload["catalog"]},
                         {"chosen.csv", "unselected.csv"})
        self.assertEqual(payload["source"]["file"], "chosen.csv")

    def test_model_pricing_parser_validates_json_and_rates(self):
        self.assertEqual(model_pricing(None), {})
        self.assertEqual(model_pricing('{"m":{"input_per_million_usd":1,"output_per_million_usd":2}}')["m"][
            "output_per_million_usd"], 2)
        with self.assertRaisesRegex(ValueError, "valid JSON"):
            model_pricing("{'m': 1}")
        with self.assertRaisesRegex(ValueError, "non-negative"):
            model_pricing('{"m":{"input_per_million_usd":-1,"output_per_million_usd":2}}')

