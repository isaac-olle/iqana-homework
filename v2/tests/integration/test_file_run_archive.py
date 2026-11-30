"""FileRunArchive writes a finished run to real files in a temporary folder."""
import json
import re
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4

from iqana.modules.report.domain.report import Report
from iqana.modules.report.infrastructure.file_run_archive import FileRunArchive
from tests.support import NOW, contexter, failed_mixer, primitives, reporter


class Monitoring:
    def __init__(self, events):
        self.events = events

    def get_events(self, run_id):
        return [event for event in self.events if event["run_id"] == run_id]

    def usage_summary(self, run_id):
        return {"run_id": run_id, "model_calls": 1, "money_usd": 0.01}


def finished(*results, prompt="BTC in 2024"):
    report = Report.open(uuid4(), prompt, NOW)
    for result in results:
        report.record(primitives(result, report.id))
    return report


class FileRunArchiveTest(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name) / "outputs"

    def archive(self, report):
        events = [{"run_id": str(report.id), "event": "run_completed"}, {"run_id": "other", "event": "x"}]
        FileRunArchive(self.folder, Monitoring(events)).store(report)
        return self.folder / str(report.id)

    def test_a_completed_run_leaves_its_report_its_data_and_a_viewer(self):
        report = finished(contexter(), reporter("# Findings\n\nPrice rose."))
        folder = self.archive(report)
        self.assertEqual(sorted(path.name for path in folder.iterdir()), ["report.md", "run.json", "viewer.html"])
        self.assertIn("# Findings\n\nPrice rose.", (folder / "report.md").read_text(encoding="utf-8"))
        run = json.loads((folder / "run.json").read_text(encoding="utf-8"))
        self.assertEqual(run["report"], report.to_document())
        self.assertEqual(run["monitoring"]["events"], [{"run_id": str(report.id), "event": "run_completed"}])
        self.assertEqual(run["monitoring"]["usage"]["model_calls"], 1)

    def test_the_viewer_embeds_the_run_even_when_the_text_could_close_its_script(self):
        report = finished(reporter("Beware </script><script>alert(1)</script>"))
        viewer = (self.archive(report) / "viewer.html").read_text(encoding="utf-8")
        embedded = re.search(r'<script id="run-data" type="application/json">(.*?)</script>', viewer, re.S).group(1)
        self.assertNotIn("</", embedded)
        self.assertEqual(json.loads(embedded)["report"]["report"], "Beware </script><script>alert(1)</script>")

    def test_a_failed_run_explains_the_failure_instead_of_a_report(self):
        report = finished(contexter(), failed_mixer())
        text = (self.archive(report) / "report.md").read_text(encoding="utf-8")
        self.assertIn("# The run failed", text)
        self.assertIn("- **mixer**: bad", text)

    def test_archiving_again_replaces_the_files_without_leaving_partial_ones(self):
        report = finished(reporter("first"))
        self.archive(report)
        report.report = "second"
        folder = self.archive(report)
        self.assertIn("second", (folder / "report.md").read_text(encoding="utf-8"))
        self.assertEqual(sorted(path.name for path in folder.iterdir()), ["report.md", "run.json", "viewer.html"])


if __name__ == "__main__":
    unittest.main()
