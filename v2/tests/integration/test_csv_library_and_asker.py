import unittest
from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory

from iqana.modules.step.domain.evidence import EvidenceRequest
from iqana.modules.step.infrastructure.catalog_evidence_asker import CatalogEvidenceAsker
from iqana.modules.step.infrastructure.metrics import MetricCalculatorAdapter
from iqana.modules.step.infrastructure.csv_library import CsvLibrary


class CsvLibraryAndAskerTest(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.temp = TemporaryDirectory()
        self.folder = Path(self.temp.name)
        (self.folder / "data").mkdir()
        (self.folder / "data_dictionary.md").write_text(
            "| `btc_glassnode_fixture.csv` | Fixture Glassnode data |\n", encoding="utf-8")
        (self.folder / "data" / "btc_glassnode_fixture.csv").write_text(
            "timestamp,metric\n01/01/24 00:00,1\n01/02/24 00:00,2\n"
            "01/02/24 00:00,4\n01/03/24 00:00,3\n", encoding="utf-8")

    async def asyncTearDown(self):
        self.temp.cleanup()

    async def test_catalog_detects_conflicting_duplicates_and_series_uses_last_value(self):
        library = CsvLibrary(self.folder)
        catalog = await library.catalog()
        self.assertIn("btc_glassnode_fixture.csv", catalog.sources)
        issue = next(item for item in catalog.data_quality
                     if item.code == "conflicting_duplicate_timestamps")
        self.assertEqual(issue.severity, "error")
        self.assertEqual(issue.columns, ["metric"])
        series = await library.series("btc_glassnode_fixture.csv", "metric")
        self.assertEqual([point["value"] for point in series["points"]], [1, 4, 3])
        with self.assertRaises(KeyError):
            await library.series("missing.csv", "metric")

    async def test_asker_calculates_selected_file_and_reports_unavailable_requests(self):
        library = CsvLibrary(self.folder)
        catalog = await library.catalog()
        asker = CatalogEvidenceAsker(MetricCalculatorAdapter(self.folder))
        answer = await asker.ask(catalog, [
            EvidenceRequest(file="btc_glassnode_fixture.csv", column="metric", operation="range",
                            start=date(2024, 1, 1), end=date(2024, 1, 3)),
            EvidenceRequest(file="missing.csv", column="metric", operation="mean"),
            EvidenceRequest(file="btc_glassnode_fixture.csv", column="unknown", operation="mean"),
        ], date(2024, 1, 1), date(2024, 1, 3))
        self.assertEqual(len(answer.evidence), 1)
        self.assertEqual(answer.evidence[0]["value"], [1, 4])
        self.assertEqual(len(answer.missing_information), 2)
        self.assertTrue(any("not in the file" in item for item in answer.missing_information))

