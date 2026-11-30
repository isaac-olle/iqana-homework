from datetime import date

from iqana.shared.ports.sources import Catalog, Context, Selection
from ..domain.contracts import FileAnalysisValidator
from ..domain.evidence import AnalysisTurn
from .agents.file_analysis.insighter_adapter import FileInsights
from .swapper import ScanChunk


class FileAnalysisOutputValidator(FileAnalysisValidator):
    """Checks that what the Insighter and the Data Analyzer return is consistent with the
    scanned chunks, the catalog and the report period. A non-empty string is the reason to reject."""

    def validate_insights(self, insights: FileInsights, chunks: list[ScanChunk], selection: Selection,
                          start: date, end: date) -> str:
        chunks_by_id = {chunk.id: chunk for chunk in chunks}
        insight_ids = [insight.id for insight in insights.insights]
        if len(set(insight_ids)) != len(insight_ids):
            return "Each insight must have a unique ID."
        for insight in insights.insights:
            if not insight.id.strip():
                return "Each insight must have a non-empty ID."
            if insight.column not in selection.columns:
                return "Insights may refer only to selected columns."
            if insight.start > insight.end or insight.start < start or insight.end > end:
                return "Insight dates must fall within the analyzed period."
            if not insight.supporting_chunks or not set(insight.supporting_chunks) <= chunks_by_id.keys():
                return "Each insight must cite existing evidence chunks."
            supporting = [chunks_by_id[chunk_id] for chunk_id in insight.supporting_chunks]
            if any(insight.column not in chunk.columns for chunk in supporting):
                return "Cited chunks must include the insight column."
            if insight.start < min(chunk.start for chunk in supporting) or insight.end > max(
                    chunk.end for chunk in supporting):
                return "Insight dates must fall within the supporting chunks."
        return ""

    def validate_analysis(self, turn: AnalysisTurn, catalog: Catalog, context: Context,
                          evidence: list[dict]) -> str:
        available = {
            (str(row["file"]), str(row["column"]), str(row["operation"]), str(row["window"]))
            for row in evidence
        }
        for finding in turn.findings:
            if not finding.evidence:
                return "Each Data Analyzer finding must cite at least one verified measurement."
            for reference in finding.evidence:
                key = (reference.file, reference.column, reference.operation, reference.window)
                if key not in available:
                    return f"Finding cites unavailable measurement {key!r}. Request it from the Asker first."
        requested = set()
        for request in turn.evidence_requests:
            source = catalog.sources.get(request.file)
            if source is None or request.column not in source.columns:
                return "Evidence requests must name a file and column present in the full catalog."
            if (request.start is None) != (request.end is None):
                return "Evidence requests must specify both dates or neither."
            if request.start is not None and (request.start > request.end or request.start < context.start
                                              or request.end > context.end):
                return "Evidence request windows must be ordered and within the report period."
            key = (request.file, request.column, request.operation, request.start, request.end)
            if key in requested:
                return "Evidence requests must not contain duplicates."
            requested.add(key)
        if not turn.findings and not turn.evidence_requests and not turn.missing_information:
            return "Return findings, request evidence, or explain what information is missing."
        return ""
