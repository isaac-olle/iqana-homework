from datetime import date
from typing import Literal

from pydantic import BaseModel, Field

from iqana.modules.step.domain.file_analysis_inputs import ScannedStudy
from iqana.modules.step.domain.stepResults.insighter_step_result import InsighterStepResult
from iqana.shared.infrastructure.markdown_adapter import MarkdownAdapter
from iqana.shared.infrastructure.reviewable_adapter import ReviewableAdapter
from iqana.shared.ports.agent_results import ReviewFailed
from ...swapper import ScanChunk


class CandidateInsight(BaseModel):
    id: str
    column: str
    start: date
    end: date
    pattern: Literal["increase", "decrease", "extreme", "volatility", "other"]
    observation: str
    supporting_chunks: list[str]


class FileInsights(BaseModel):
    """The JSON the Insighter returns: at most five leads that cite scan chunks."""

    insights: list[CandidateInsight] = Field(max_length=5)


def study_inputs(request) -> dict:
    context = request.context
    return dict(market_or_asset=context.market_or_asset, interests=context.interests,
                objective=context.objective, start=str(context.start), end=str(context.end),
                source=request.selection.model_dump(), description=request.source.description,
                kind=request.source.kind, dictionary=request.dictionary)


class InsighterAdapter(MarkdownAdapter[FileInsights], ReviewableAdapter):
    name = "insighter"
    output_type = FileInsights

    def __init__(self, gateway, call_runner, critic_manager, validator):
        MarkdownAdapter.__init__(self, gateway)
        ReviewableAdapter.__init__(self, call_runner, critic_manager)
        self.validator = validator

    def build_input(self, request: ScannedStudy) -> dict:
        return dict(study_inputs(request.study), chunks=request.chunks)

    async def insight(self, study: ScannedStudy, run_id: str) -> InsighterStepResult:
        selection, context = study.study.selection, study.study.context
        try:
            execution = await self.execute(study, run_id=run_id, agent_name=self.name,
                                           flavour=self.name, acceptance_threshold="acceptable")
            insights = execution.output
            error = self.validator.validate_insights(
                insights, [ScanChunk.model_validate(chunk) for chunk in study.chunks],
                selection, context.start, context.end)
            if error:
                raise ValueError(error)
            return InsighterStepResult.new_succeeded(
                file=selection.file, insights=insights.model_dump(mode="json"), execution=execution,
                input={"prompt": study.prompt, "selection": selection.model_dump(mode="json"),
                       "context": context.model_dump(mode="json"), "chunks": study.chunks})
        except ReviewFailed as exc:
            return InsighterStepResult.new_failed(
                file=selection.file, error=str(exc),
                input={"prompt": study.prompt, "selection": selection.model_dump(mode="json")},
                missing_information=[f"{selection.file}: preliminary discovery incomplete ({exc})"])
