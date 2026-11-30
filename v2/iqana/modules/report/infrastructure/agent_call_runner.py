from collections.abc import Awaitable, Callable
from dataclasses import asdict
from time import perf_counter
from typing import TypeVar

from pydantic import BaseModel

from iqana.shared.ports.agent_gateway import AgentExecution
from ..domain.agent_call import AgentCall, TokenUsage
from ..domain.contracts import AgentCallMonitoring

Output = TypeVar("Output", bound=BaseModel)


class AgentCallRunner:
    """Record one model invocation and publish its lifecycle events."""

    def __init__(self, monitoring: AgentCallMonitoring):
        self.monitoring = monitoring

    async def execute(self, *, run_id: str, stage: str, attempt: int,
                      call_kind: str, agent: str, reviewed_step: bool,
                      operation: Callable[[], Awaitable[AgentExecution[Output]]]) -> Output:
        call = AgentCall.start(run_id=run_id, stage=stage, attempt=attempt,
                               call_kind=call_kind, agent=agent, reviewed_step=reviewed_step)
        self.monitoring.publish(call.pull_events())
        started = perf_counter()
        try:
            execution = await operation()
            call.complete(model=execution.model, duration_ms=execution.duration_ms,
                          money_usd=execution.money_usd,
                          usage=TokenUsage(**asdict(execution.usage)))
        except Exception as exc:
            if call.status == "running":
                call.fail(duration_ms=round((perf_counter() - started) * 1000, 2),
                          error_type=type(exc).__name__,
                          message=str(exc) or type(exc).__name__)
            self.monitoring.publish(call.pull_events())
            raise
        self.monitoring.publish(call.pull_events())
        return execution.output
