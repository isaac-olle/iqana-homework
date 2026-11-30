from ...domain.inputs import ReportEvidence
from ...domain.stepResults import MixerStepResult
from ...domain.validation import validate_synthesis
from iqana.shared.ports.agent_results import Findings
from iqana.shared.infrastructure.markdown_adapter import MarkdownAdapter
from iqana.shared.infrastructure.reviewable_adapter import ReviewableAdapter


def mixer_inputs(request: ReportEvidence) -> dict:
    """What the Mixer and the Reporter read. Per file only its findings, the Insighter's leads and its
    gaps; the verified measurements appear once, in `evidence`. Scan chunks, step inputs and review
    traces stay out: they repeat data already here or are not citable."""
    return dict(prompt=request.prompt, context=request.context.model_dump(mode="json"),
                missing_information=request.missing_information,
                dictionary=request.dictionary, evidence=request.evidence,
                data_quality=[issue.model_dump(mode="json") for issue in request.data_quality],
                sources=[dict(file=source.file,
                              findings=[finding.model_dump(mode="json") for finding in source.findings],
                              insights=source.insights,
                              missing_information=source.missing_information)
                         for source in request.sources])


class MixerAdapter(MarkdownAdapter[Findings], ReviewableAdapter):
    name = "mixer"
    output_type = Findings

    def __init__(self, gateway, call_runner, critic_manager):
        MarkdownAdapter.__init__(self, gateway)
        ReviewableAdapter.__init__(self, call_runner, critic_manager)

    def build_input(self, request: ReportEvidence) -> dict:
        return mixer_inputs(request)

    def critic_view(self, request: ReportEvidence) -> dict:
        return self.build_input(request)

    async def mix(self, evidence: ReportEvidence, run_id: str) -> MixerStepResult:
        step_input = {"prompt": evidence.prompt}
        execution = None
        try:
            execution = await self.execute(evidence, run_id=run_id,
                                           agent_name=self.name, flavour=self.name)
            synthesis = execution.output
            validation_error = validate_synthesis(synthesis, evidence.evidence)
            if validation_error:
                raise ValueError(validation_error)
            return MixerStepResult.new_succeeded(synthesis=synthesis, input=step_input,
                                                 execution=execution)
        except Exception as exc:
            return MixerStepResult.new_failed(error=str(exc) or type(exc).__name__,
                                              input=step_input, execution=execution)
