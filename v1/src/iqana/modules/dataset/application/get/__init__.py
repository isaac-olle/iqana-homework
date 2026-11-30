"""Query use case for retrieving completed analyses."""

from __future__ import annotations

from typing import Protocol

class AnalysisReader(Protocol):
    def list_runs(self) -> list[dict[str, object]]: ...
    def get_report(self, run_id: str) -> str: ...
    def get_detail(self, run_id: str) -> dict[str, object]: ...


class GetAnalysis:
    def __init__(self, reader: AnalysisReader) -> None:
        self._reader = reader

    def list(self) -> list[dict[str, object]]:
        return self._reader.list_runs()

    def report(self, run_id: str) -> str:
        return self._reader.get_report(run_id)

    def detail(self, run_id: str) -> dict[str, object]:
        return self._reader.get_detail(run_id)
