"""FileAnalysisOutputValidator against the real agent output models."""
import unittest
from datetime import date

from iqana.modules.step.domain.evidence import AnalysisTurn
from iqana.modules.step.infrastructure.agents.file_analysis.insighter_adapter import CandidateInsight, FileInsights
from iqana.modules.step.infrastructure.file_analysis_output_validator import FileAnalysisOutputValidator
from iqana.modules.step.infrastructure.swapper import ColumnScan, ScanChunk
from iqana.shared.ports.agent_results import AnalyticalFinding
from iqana.shared.ports.sources import Catalog, Context, Selection, Source


class FileAnalysisOutputValidatorTest(unittest.TestCase):
    def setUp(self):
        self.validator = FileAnalysisOutputValidator()
        self.source = Source("a.csv", "daily", "metric source", ("x",), date(2024, 1, 1),
                             date(2024, 1, 3), {"x": (date(2024, 1, 1), date(2024, 1, 3))})
        self.context = Context(market_or_asset="BTC", interests=["x"], objective="Analyze BTC",
                               start=date(2024, 1, 1), end=date(2024, 1, 3),
                               files=[Selection(file="a.csv", columns=["x"], reason="relevant")],
                               missing_information=[])
        self.scan = ScanChunk(
            id="chunk_0001", start=date(2024, 1, 1), end=date(2024, 1, 3), recency_weight=1,
            granularity="standard",
            columns={"x": ColumnScan(valid_days=3, first=1, last=3, minimum=1,
                                     minimum_date=date(2024, 1, 1), maximum=3,
                                     maximum_date=date(2024, 1, 3), mean=2, std_dev=1, change_pct=200)})
        self.insight = CandidateInsight(id="i1", column="x", start=date(2024, 1, 1), end=date(2024, 1, 3),
                                        pattern="increase", observation="rises",
                                        supporting_chunks=["chunk_0001"])

    def insights(self, **changes):
        return self.validator.validate_insights(
            FileInsights(insights=[self.insight.model_copy(update=changes)]), [self.scan],
            self.context.files[0], self.context.start, self.context.end)

    def test_accepts_an_insight_that_cites_a_chunk_with_a_selected_column(self):
        self.assertEqual(self.insights(), "")

    def test_rejects_insights_that_break_the_rules(self):
        self.assertIn("selected columns", self.insights(column="y"))
        self.assertIn("existing evidence chunks", self.insights(supporting_chunks=["missing"]))
        self.assertIn("analyzed period", self.insights(end=date(2024, 2, 1)))
        self.assertIn("non-empty ID", self.insights(id=" "))

    def test_data_analyzer_must_cite_measurements_that_were_computed(self):
        catalog = Catalog("dictionary", {"a.csv": self.source}, [])
        finding = AnalyticalFinding(
            observation="change", observed_relationship="alone", interpretation="activity",
            hypothesis_and_limits="limits",
            evidence=[dict(file="a.csv", column="x", operation="mean", window="2024")])
        turn = AnalysisTurn(findings=[finding])
        row = dict(file="a.csv", column="x", operation="mean", window="2024")
        self.assertIn("unavailable measurement", self.validator.validate_analysis(turn, catalog, self.context, []))
        self.assertEqual(self.validator.validate_analysis(turn, catalog, self.context, [row]), "")

    def test_data_analyzer_requests_must_name_a_catalog_column_and_a_valid_window(self):
        catalog = Catalog("dictionary", {"a.csv": self.source}, [])
        request = dict(file="a.csv", column="x", operation="mean")
        self.assertEqual(self.validator.validate_analysis(
            AnalysisTurn(findings=[], evidence_requests=[request]), catalog, self.context, []), "")
        for changes, text in ((dict(column="y"), "present in the full catalog"),
                              (dict(start=date(2024, 1, 1)), "both dates or neither"),
                              (dict(start=date(2023, 1, 1), end=date(2024, 1, 2)), "within the report period")):
            turn = AnalysisTurn(findings=[], evidence_requests=[dict(request, **changes)])
            self.assertIn(text, self.validator.validate_analysis(turn, catalog, self.context, []))
        self.assertIn("Return findings", self.validator.validate_analysis(
            AnalysisTurn(findings=[]), catalog, self.context, []))
