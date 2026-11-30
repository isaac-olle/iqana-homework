"""Contracts implemented by report infrastructure adapters."""
from __future__ import annotations
from datetime import date
from typing import Protocol

from iqana.shared.ports.sources import Catalog
from uuid import UUID
from .report import Report
from .agent_call import AgentCallEvent


class AgentCallMonitoring(Protocol):
    def log(self, run_id: str, event: str, **data: object) -> None: ...
    def publish(self, events: list[AgentCallEvent]) -> None: ...


class AgentCallQueries(Protocol):
    def get_events(self, run_id: str) -> list[dict]: ...
    def get_agent_errors(self, run_id: str) -> list[dict]: ...
    def usage_summary(self, run_id: str) -> dict | None: ...
    def usage_summaries(self, run_ids: list[str]) -> dict[str, dict]: ...


class SourceLibrary(Protocol):
    async def catalog(self) -> Catalog: ...

    async def series(self, file: str, column: str, start: date | None = None,
                     end: date | None = None) -> dict: ...


class ReportRepository(Protocol):
    """Write side: the report aggregate the event handlers keep up to date."""
    def save(self, report: Report) -> None: ...
    def get(self, report_id: UUID) -> Report | None: ...


class RunArchive(Protocol):
    """Keeps a finished run where it can be read without the service (outputs/<report_id>/)."""
    def store(self, report: Report) -> None: ...


class ReportQueries(Protocol):
    """Read side: the documents the API serves."""
    def get(self, run_id: str) -> dict | None: ...
    def list_reports(self, limit: int = 50) -> list[dict]: ...
