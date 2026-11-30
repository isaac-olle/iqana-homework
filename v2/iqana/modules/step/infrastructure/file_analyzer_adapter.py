from datetime import datetime, timezone
from time import perf_counter

from iqana.shared.ports.agent_results import ReviewFailed
from iqana.shared.ports.sources import Catalog, Context
from ..domain.contracts import FileAnalyzer as FileAnalyzerPort, JobRunner
from ..domain.information_gaps import coverage_gaps
from ..domain.stepResults.file_analyzer_step_result import FileAnalyzerStepResult
from ..domain_services.analyze_csv_file import AnalyzeCsvFile
from .file_analysis_job import FileAnalysisJob


class FileAnalyzerAdapter(FileAnalyzerPort):
    """Creates one analysis job per selected file and delegates their execution to the runner."""

    def __init__(self, analyze_csv_file: AnalyzeCsvFile, job_runner: JobRunner, catalog: Catalog):
        self.analyze_csv_file = analyze_csv_file
        self.job_runner = job_runner
        self.catalog = catalog

    async def analyze(self, prompt: str, context: Context, run_id: str) -> FileAnalyzerStepResult:
        started_at = datetime.now(timezone.utc)
        started = perf_counter()
        try:
            jobs = [FileAnalysisJob(self.analyze_csv_file, prompt, selection, context,
                                    self.catalog, run_id) for selection in context.files]
            outcomes = await self.job_runner.run(jobs)
            analyses, gaps = [], list(context.missing_information)
            for selection, outcome in zip(context.files, outcomes, strict=True):
                if isinstance(outcome, (ReviewFailed, OSError)):
                    gaps.append(f"{selection.file}: analysis incomplete ({outcome})")
                elif isinstance(outcome, BaseException):
                    raise outcome
                else:
                    analyses.append(outcome)
                    gaps.extend(outcome.missing_information)
                    gaps.extend(coverage_gaps(selection, self.catalog.sources[selection.file], context))
                    gaps.extend(outcome.discovery_gaps)
            return FileAnalyzerStepResult.new_succeeded(
                prompt=prompt, context=context, file_analyses=analyses, gaps=gaps,
                data_quality=self.catalog.data_quality, dictionary=self.catalog.dictionary,
                started_at=started_at,
                duration_ms=round((perf_counter() - started) * 1000, 2))
        except Exception as exc:
            return FileAnalyzerStepResult.new_failed(
                prompt=prompt, error=str(exc) or type(exc).__name__, started_at=started_at,
                duration_ms=round((perf_counter() - started) * 1000, 2))
