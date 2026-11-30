"""Writes every finished run to outputs/<report_id>/ so it can be read without the service."""
import json
from pathlib import Path

from iqana.modules.report.domain.contracts import AgentCallQueries
from iqana.modules.report.domain.report import Report

VIEWER_TEMPLATE = Path(__file__).with_name("run_viewer.html")
DATA_MARKER = "/*RUN_DATA*/null"


class FileRunArchive:
    """Leaves three files per run:

    - ``report.md``: the final report, or why the run failed;
    - ``run.json``: the report document (every step with its inputs, outputs, measurements and Critic
      reviews) and the monitoring events of every model call;
    - ``viewer.html``: a static page that shows ``run.json``; it opens from disk, without the server.
    """

    def __init__(self, folder: Path, monitoring: AgentCallQueries):
        self.folder = folder
        self.monitoring = monitoring

    def store(self, report: Report) -> None:
        document = report.to_document()
        run_id = document["id"]
        run = {"report": document,
               "monitoring": {"events": self.monitoring.get_events(run_id),
                              "usage": self.monitoring.usage_summary(run_id)}}
        content = json.dumps(run, indent=2, ensure_ascii=False, default=str)
        folder = self.folder / run_id
        folder.mkdir(parents=True, exist_ok=True)
        _write(folder / "run.json", content)
        _write(folder / "report.md", _markdown(document))
        _write(folder / "viewer.html", _viewer(content))


def _write(path: Path, text: str) -> None:
    """Replace the file in one step, so a reader never sees half of it."""
    partial = path.with_name(path.name + ".partial")
    partial.write_text(text, encoding="utf-8")
    partial.replace(path)


def _markdown(document: dict) -> str:
    lines = [f"<!-- Iqana run {document['id']} · status: {document['status']} · "
             f"requested at {document['requested_at']} -->", ""]
    if document["status"] == "completed" and document["report"]:
        lines.append(document["report"].rstrip())
    else:
        lines += [f"# The run {document['status']}", "", f"Request: {document['prompt']}", ""]
        for error in document["agent_errors"]:
            lines.append(f"- **{error.get('stage', 'unknown')}**: {error.get('message', '')}")
    if document["missing_information"]:
        lines += ["", "## Information the run could not use", ""]
        lines += [f"- {gap}" for gap in document["missing_information"]]
    return "\n".join(lines) + "\n"


def _viewer(content: str) -> str:
    # "</" inside a <script> would close it early; "<\/" is the same string for JSON.parse.
    return VIEWER_TEMPLATE.read_text(encoding="utf-8").replace(DATA_MARKER, content.replace("</", "<\\/"))
