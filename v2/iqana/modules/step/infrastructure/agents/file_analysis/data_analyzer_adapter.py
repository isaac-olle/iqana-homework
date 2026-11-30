from iqana.modules.step.domain.file_analysis_inputs import DataAnalysisStudy
from iqana.modules.step.domain.evidence import AnalysisTurn
from iqana.shared.infrastructure.markdown_adapter import MarkdownAdapter
from iqana.shared.infrastructure.reviewable_adapter import ReviewableAdapter


class DataAnalyzerAdapter(MarkdownAdapter[AnalysisTurn], ReviewableAdapter):
    name = "data_analyzer"
    output_type = AnalysisTurn

    def __init__(self, gateway, call_runner, critic_manager):
        MarkdownAdapter.__init__(self, gateway)
        ReviewableAdapter.__init__(self, call_runner, critic_manager)

    def build_input(self, request: DataAnalysisStudy) -> dict:
        catalog = request.catalog
        study = request.study
        return dict(
            prompt=request.prompt,
            context=request.context.model_dump(mode="json"),
            source=dict(
                file=study.selection.file,
                columns=study.selection.columns,
                reason=study.selection.reason,
                kind=study.source.kind,
                description=study.source.description,
                column_coverage={column: [first.isoformat() if first else None,
                                          last.isoformat() if last else None]
                                 for column, (first, last) in study.source.column_coverage.items()},
            ),
            catalog=[dict(file=source.name, kind=source.kind, description=source.description,
                          columns=list(source.columns), first=source.first.isoformat(),
                          last=source.last.isoformat(),
                          column_coverage={column: [first.isoformat() if first else None,
                                                    last.isoformat() if last else None]
                                           for column, (first, last) in source.column_coverage.items()})
                     for source in catalog.sources.values()],
            dictionary=catalog.dictionary,
            unavailable=catalog.unavailable,
            data_quality=[issue.model_dump(mode="json") for issue in catalog.data_quality],
            chunks=request.chunks,
            insighter_results=request.insights,
            evidence=request.evidence,
            prior_findings=[item.model_dump(mode="json") for item in request.prior_findings],
            missing_information=request.missing_information,
        )
