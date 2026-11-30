from iqana.modules.step.domain.contracts import Job
from iqana.modules.step.domain.file_analysis_result import FileAnalysis
from iqana.modules.step.domain_services.analyze_csv_file import AnalyzeCsvFile
from iqana.shared.ports.sources import Catalog, Context, Selection


class FileAnalysisJob(Job):
    """Analysis of one selected file, ready to be executed by a JobRunner."""

    def __init__(self, analyze_csv_file: AnalyzeCsvFile, prompt: str, selection: Selection,
                 context: Context, catalog: Catalog, run_id: str):
        self.analyze_csv_file = analyze_csv_file
        self.prompt = prompt
        self.selection = selection
        self.context = context
        self.catalog = catalog
        self.run_id = run_id

    async def run(self) -> FileAnalysis:
        return await self.analyze_csv_file.execute(
            self.prompt, self.selection, self.catalog.sources[self.selection.file],
            self.context, self.catalog, self.run_id)
