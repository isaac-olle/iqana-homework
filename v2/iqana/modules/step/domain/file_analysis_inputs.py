from dataclasses import dataclass

from iqana.shared.ports.sources import Context, Selection, Source
from iqana.shared.ports.sources import Catalog
from iqana.shared.ports.agent_results import AnalyticalFinding


@dataclass(frozen=True)
class FileStudy:
    selection: Selection
    source: Source
    context: Context
    dictionary: str


@dataclass(frozen=True)
class ScannedStudy:
    study: FileStudy
    chunks: list[dict]
    prompt: str


@dataclass(frozen=True)
class DataAnalysisStudy:
    prompt: str
    context: Context
    study: FileStudy
    chunks: list[dict]
    insights: dict
    catalog: Catalog
    evidence: list[dict]
    prior_findings: list[AnalyticalFinding]
    missing_information: list[str]


@dataclass(frozen=True)
class EvidenceAnswer:
    evidence: list[dict]
    missing_information: list[str]




