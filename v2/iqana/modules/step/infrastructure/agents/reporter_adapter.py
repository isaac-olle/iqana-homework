from ...domain.inputs import ReportBrief
from ...domain.stepResults.reporter_step_result import ReportDraft, ReporterStepResult
from iqana.shared.infrastructure.markdown_adapter import MarkdownAdapter
from iqana.shared.infrastructure.reviewable_adapter import ReviewableAdapter
from .mixer_adapter import mixer_inputs


class ReporterAdapter(MarkdownAdapter[ReportDraft], ReviewableAdapter):
    name = "reporter"
    output_type = ReportDraft

    def __init__(self, gateway, call_runner, critic_manager):
        MarkdownAdapter.__init__(self, gateway)
        ReviewableAdapter.__init__(self, call_runner, critic_manager)

    def critic_view(self, request: ReportBrief) -> dict:
        return self.build_input(request)

    def build_input(self, request: ReportBrief) -> dict:
        return dict(mixer_inputs(request.evidence), synthesis=request.synthesis.model_dump(),
                    missing_information=request.missing_information)

    async def report(self, brief: ReportBrief, run_id: str) -> ReporterStepResult:
        step_input = {"prompt": brief.evidence.prompt}
        execution = None
        try:
            execution = await self.execute(brief, run_id=run_id,
                                           agent_name=self.name, flavour=self.name)
            return ReporterStepResult.new_succeeded(draft=execution.output, input=step_input,
                                                    execution=execution)
        except Exception as exc:
            return ReporterStepResult.new_failed(error=str(exc) or type(exc).__name__,
                                                 input=step_input, execution=execution)
