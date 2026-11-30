from datetime import datetime, timezone

from iqana.shared.ports.agent_results import ReviewFailed
from iqana.shared.ports.sources import Catalog, Context, Selection, Source
from iqana.modules.step.domain.evidence import AnalysisTurn, EvidenceRequest
from iqana.modules.step.domain.file_analysis_inputs import DataAnalysisStudy, EvidenceAnswer, FileStudy, ScannedStudy
from iqana.modules.step.domain.stepResults.insighter_step_result import NO_INSIGHTS
from iqana.modules.step.domain.file_analysis_result import FileAnalysis
from iqana.modules.step.domain.step_results import StepResults
from iqana.modules.step.domain.stepResults import DataAnalyzerStepResult
from iqana.modules.step.domain.contracts import EvidenceAsker, FileAnalysisAgents, FileAnalysisValidator, FileSwapper

MAX_ANALYSIS_ROUNDS = 5


class AnalyzeCsvFile:
    """Run Swapper, Insighter, Asker and Data Analyzer for one selected file."""

    def __init__(self, swapper: FileSwapper, agents: FileAnalysisAgents,
                 asker: EvidenceAsker, validator: FileAnalysisValidator):
        self.swapper = swapper
        self.agents = agents
        self.asker = asker
        self.validator = validator

    async def execute(self, prompt: str, selection: Selection, source: Source,
                      context: Context, catalog: Catalog, run_id: str) -> FileAnalysis:
        steps = StepResults()
        study = FileStudy(selection, source, context, catalog.dictionary)

        swap_step = await self.swapper.swap(source, selection, context.start, context.end)
        steps.add(swap_step)
        chunks = swap_step.chunks

        insight_step = await self.agents.insighter.insight(ScannedStudy(study, chunks, prompt), run_id)
        steps.add(insight_step)
        insights = insight_step.result or dict(NO_INSIGHTS)
        discovery_gaps = list(insight_step.missing_information)

        gaps = list(discovery_gaps)
        evidence: list[dict] = []
        findings = []
        requested_keys = set()
        analyzer_input = None
        analyzer_execution = None
        analyzer_error = None
        for round_number in range(1, MAX_ANALYSIS_ROUNDS + 2):
            analyzer_input = DataAnalysisStudy(
                prompt=prompt, context=context, study=study, chunks=chunks,
                insights=insights, catalog=catalog, evidence=evidence,
                prior_findings=findings, missing_information=gaps)
            try:
                analyzer_execution = await self.agents.data_analyzer.execute(
                    analyzer_input, run_id=run_id, agent_name="data_analyzer", flavour="data_analyzer")
                turn: AnalysisTurn = analyzer_execution.output
                error = self.validator.validate_analysis(turn, catalog, context, evidence)
                if error:
                    raise ValueError(error)
            except ReviewFailed as exc:
                analyzer_error = str(exc)
                gaps.append(f"{selection.file}: data analysis incomplete ({exc})")
                break
            findings = turn.findings
            gaps = list(dict.fromkeys([*gaps, *turn.missing_information]))
            fresh_requests: list[EvidenceRequest] = []
            for request in turn.evidence_requests:
                key = (request.file, request.column, request.operation, request.start, request.end)
                if key not in requested_keys:
                    requested_keys.add(key)
                    fresh_requests.append(request)
            if not fresh_requests:
                break
            if round_number > MAX_ANALYSIS_ROUNDS:
                gaps.append(f"{selection.file}: Data Analyzer reached the {MAX_ANALYSIS_ROUNDS}-round evidence-request limit.")
                break
            try:
                answer: EvidenceAnswer = await self.asker.ask(catalog, fresh_requests, context.start, context.end)
            except Exception as exc:
                gaps.append(f"{selection.file}: Asker could not calculate requested evidence ({type(exc).__name__}).")
                break
            evidence.extend(answer.evidence)
            gaps = list(dict.fromkeys([*gaps, *answer.missing_information]))

        if analyzer_input is not None:
            now = datetime.now(timezone.utc)
            steps.add(DataAnalyzerStepResult(
                file=selection.file, status="failed" if analyzer_error else "completed",
                error=analyzer_error, input={"prompt": analyzer_input.prompt,
                    "context": context.model_dump(mode="json"),
                    "selection": selection.model_dump(mode="json"),
                    "catalog": list(catalog.sources), "evidence": evidence},
                started_at=(analyzer_execution.started_at if analyzer_execution and analyzer_execution.started_at else now),
                finished_at=now,
                duration_ms=analyzer_execution.duration_ms if analyzer_execution else 0,
                cost_usd=None,
                findings=findings, evidence=evidence, missing_information=gaps,
                critic_steps=list(analyzer_execution.critic_steps) if analyzer_execution else []))

        return FileAnalysis(file=selection.file, steps=steps)
