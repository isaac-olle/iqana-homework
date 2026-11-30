"""Resolve Data Analyzer evidence requests against the complete file catalog."""
from datetime import date

from iqana.modules.step.domain.file_analysis_inputs import EvidenceAnswer
from iqana.modules.step.domain.contracts import MetricCalculator
from iqana.modules.step.domain.evidence import EvidenceRequest, Measurement
from iqana.shared.ports.sources import Catalog


class CatalogEvidenceAsker:
    def __init__(self, calculator: MetricCalculator):
        self.calculator = calculator

    async def ask(self, catalog: Catalog, requests: list[EvidenceRequest],
                  start: date, end: date) -> EvidenceAnswer:
        evidence = []
        missing = []
        unique = []
        seen = set()
        for request in requests:
            key = (request.file, request.column, request.operation, request.start, request.end)
            if key not in seen:
                seen.add(key)
                unique.append(request)
        for request in unique:
            source = catalog.sources.get(request.file)
            if source is None:
                reason = next((item for item in catalog.unavailable
                               if request.file in item), "file is not present in the catalog")
                missing.append(f"{request.file} / {request.column}: {reason}.")
                continue
            if request.column not in source.columns:
                missing.append(f"{request.file} / {request.column}: column is not in the file.")
                continue
            if source.last < start or source.first > end:
                missing.append(f"{request.file} / {request.column}: no coverage in the requested period.")
                continue
            request_start = request.start or start
            request_end = request.end or end
            if request_start > request_end or request_start < start or request_end > end:
                missing.append(f"{request.file} / {request.column}: requested window is outside the report period.")
                continue
            if request_start > source.last or request_end < source.first:
                missing.append(f"{request.file} / {request.column}: no coverage in {request_start}–{request_end}.")
                continue
            measurement = Measurement(column=request.column, operation=request.operation,
                                      start=request.start, end=request.end)
            rows = await self.calculator.measure(source, [measurement], request_start, request_end)
            if not rows or all(row.get("value") is None for row in rows):
                missing.append(f"{request.file} / {request.column}: no valid values for the requested measurement.")
            for row in rows:
                evidence.append(dict(file=request.file, **row))
                row_start = date.fromisoformat(row.get("requested_start", request_start.isoformat()))
                row_end = date.fromisoformat(row.get("requested_end", request_end.isoformat()))
                column_start, column_end = source.column_coverage.get(
                    request.column, (source.first, source.last))
                available_start = max(row_start, column_start) if column_start else None
                available_end = min(row_end, column_end) if column_end else None
                expected_days = ((available_end - available_start).days + 1
                                 if available_start and available_end and available_start <= available_end else 0)
                valid_days = int(row.get("valid_days", 0))
                observed_first = row.get("first_day")
                observed_last = row.get("last_day")
                if expected_days and valid_days < expected_days:
                    missing.append(
                        f"{request.file} / {request.column} ({row.get('window')}): "
                        f"{valid_days} valid days out of {expected_days} expected within column coverage "
                        f"({available_start}–{available_end}; requested {row_start}–{row_end}); observed span "
                        f"{observed_first}–{observed_last}."
                    )
        return EvidenceAnswer(evidence=evidence, missing_information=missing)
