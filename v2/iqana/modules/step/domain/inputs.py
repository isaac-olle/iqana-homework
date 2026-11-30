from dataclasses import dataclass

from iqana.shared.ports.sources import Catalog, Context, DataQualityIssue
from iqana.shared.ports.agent_results import Findings
from .file_analysis_result import FileAnalysis


@dataclass(frozen=True)
class SourceSearch:
    prompt: str
    data_catalog: Catalog


@dataclass(frozen=True)
class ReportEvidence:
    prompt: str
    context: Context
    sources: list[FileAnalysis]
    evidence: list[dict]
    data_quality: list[DataQualityIssue]
    missing_information: list[str]
    dictionary: str = ""


@dataclass(frozen=True)
class ReportBrief:
    evidence: ReportEvidence
    synthesis: Findings
    missing_information: list[str]
