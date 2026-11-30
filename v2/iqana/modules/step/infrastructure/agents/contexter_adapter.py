from iqana.shared.domain.contracts import AgentGateway, CriticManagerPort, ModelCallRunner
from iqana.shared.infrastructure.markdown_adapter import MarkdownAdapter
from iqana.shared.infrastructure.reviewable_adapter import ReviewableAdapter
from iqana.shared.ports.sources import Context
from iqana.modules.step.domain.stepResults import ContexterStepResult
from iqana.modules.step.domain.inputs import SourceSearch


class ContexterAdapter(MarkdownAdapter[Context], ReviewableAdapter):
    name = "contexter"
    output_type = Context

    def __init__(self, gateway: AgentGateway, data_catalog, call_runner: ModelCallRunner,
                 critic_manager: CriticManagerPort):
        MarkdownAdapter.__init__(self, gateway)
        ReviewableAdapter.__init__(self, call_runner, critic_manager)
        self.data_catalog = data_catalog

    async def contextualize(self, prompt: str, run_id: str) -> ContexterStepResult:
        agent_input = SourceSearch(prompt=prompt, data_catalog=self.data_catalog)
        try:
            execution = await self.execute(agent_input, run_id=run_id, agent_name=self.name,
                                           flavour=self.name)
            return ContexterStepResult.new_succeeded(
                context=execution.output, catalog=self.data_catalog,
                input=self.build_input(agent_input), critic_steps=list(execution.critic_steps),
                execution=execution)
        except Exception as exc:
            return ContexterStepResult.new_failed(
                error=str(exc) or type(exc).__name__, catalog=self.data_catalog,
                input=self.build_input(agent_input), critic_steps=[], execution=None)

    def build_input(self, request: SourceSearch) -> dict:
        data_catalog = request.data_catalog
        catalog = [dict(file=s.name, description=s.description, columns=s.columns,
                        first=str(s.first), last=str(s.last),
                        column_coverage={column: [str(first) if first else None,
                                                  str(last) if last else None]
                                         for column, (first, last) in s.column_coverage.items()})
                   for s in data_catalog.sources.values()]
        return dict(prompt=request.prompt, catalog=catalog, dictionary=data_catalog.dictionary,
                    unavailable=data_catalog.unavailable,
                    data_quality=[issue.model_dump(mode="json") for issue in data_catalog.data_quality])
