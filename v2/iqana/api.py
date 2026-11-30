import logging
from collections.abc import Callable
from pathlib import Path
from datetime import date
from uuid import UUID

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel

from iqana.modules.text.application.submit_text import SubmitText
from iqana.modules.text.domain.text import InvalidText
from iqana.shared.errors import ConfigurationError
from iqana.modules.report.domain.contracts import ReportQueries, SourceLibrary
from iqana.modules.report.domain.contracts import AgentCallQueries


class ReportRequest(BaseModel):
    prompt: str


def create_app(build_submit_text: Callable[[], SubmitText], page: Path,
               data_library: SourceLibrary, report_queries: ReportQueries,
               monitoring: AgentCallQueries) -> FastAPI:
    app = FastAPI(title="Iqana v2")

    @app.get("/")
    def index():
        return FileResponse(page)

    @app.get("/api/data/catalog")
    async def data_catalog():
        catalog = await data_library.catalog()
        return {
            "files": [
                {"file": source.name, "kind": source.kind, "description": source.description,
                 "columns": list(source.columns), "first": source.first.isoformat(),
                 "last": source.last.isoformat(),
                 "column_coverage": {column: [first.isoformat() if first else None,
                                               last.isoformat() if last else None]
                                     for column, (first, last) in source.column_coverage.items()}}
                for source in catalog.sources.values()
            ],
            "unavailable": catalog.unavailable,
            "data_quality_severity_guide": {
                "info": "Detected issue with no material effect on metric values.",
                "warning": "Data remains usable, but has missing observations or another limitation to disclose.",
                "error": "A specific row, value, or measurement may be unreliable or excluded. This does not stop the whole report; unaffected data continues through the workflow.",
            },
            "data_quality": [issue.model_dump(mode="json") for issue in catalog.data_quality],
        }

    @app.get("/api/data/series")
    async def data_series(file: str, column: str, start: date | None = None, end: date | None = None):
        try:
            return await data_library.series(file, column, start, end)
        except KeyError as exc:
            raise HTTPException(404, str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from exc

    @app.get("/reports/{report_id}")
    def get_report(report_id: UUID):
        report = report_queries.get(str(report_id))
        if report is None:
            raise HTTPException(404, "Report not found.")
        return report

    @app.get("/reports")
    def list_reports(limit: int = 50):
        reports = report_queries.list_reports(limit)
        summaries = monitoring.usage_summaries([report["id"] for report in reports])
        for report in reports:
            report["monitoring"] = summaries.get(report["id"])
        return {"reports": reports}

    @app.get("/reports/{report_id}/events")
    def get_report_events(report_id: UUID):
        events = monitoring.get_events(str(report_id))
        if not events:
            raise HTTPException(404, "No monitoring events found for this report.")
        return {"run_id": str(report_id), "events": events}

    @app.get("/reports/{report_id}/usage")
    def get_report_usage(report_id: UUID):
        summary = monitoring.usage_summary(str(report_id))
        if summary is None:
            raise HTTPException(404, "No monitoring events found for this report.")
        return summary

    @app.post("/reports", status_code=202)
    async def request_report(request: ReportRequest):
        """Accept the request and return its id; the report is read from GET /reports/{id}."""
        try:
            return await build_submit_text().execute(request.prompt)
        except InvalidText as exc:
            raise HTTPException(422, str(exc)) from exc
        except ConfigurationError as exc:
            raise HTTPException(503, str(exc)) from exc
        except Exception as exc:
            logging.getLogger(__name__).exception("Report request error")
            raise HTTPException(502, "The report could not be requested. Check the server log.") from exc

    return app
