"""Shared execution policy for stages that are reviewed by the critic."""

from __future__ import annotations

from inspect import signature
from time import perf_counter
from typing import Callable, Generic, TypeVar

from iqana.modules.dataset.domain.errors import AgentOutputError
from iqana.modules.dataset.domain.market import ReviewResult
from iqana.modules.dataset.application.analyze.ports import RunLogger
from iqana.shared.application.ports import EventBus, WorkflowEvent

T = TypeVar("T")


class WorkflowEventSink:
    """Single event-emission boundary for the workflow."""

    def __init__(self, event_bus: EventBus | None = None, logger: RunLogger | None = None) -> None:
        self._event_bus = event_bus
        self._logger = logger

    def emit(self, run_id: str, event: str, **data: object) -> None:
        if self._event_bus:
            self._event_bus.publish(WorkflowEvent(run_id, event, data))
        elif self._logger:
            self._logger.log(run_id, event, **data)


class StepRunner(Generic[T]):
    """Run a stage, optionally review it, and retry it with critic feedback.

    Agents remain unaware of the critic. The runner owns the cross-cutting
    retry, timing, and event policy, while the caller supplies only the stage
    operations and an optional callback for retaining review results.
    """

    def __init__(
        self,
        run_id: str,
        event_sink: WorkflowEventSink,
        *,
        critic: object | None = None,
        max_retries: int = 2,
    ) -> None:
        self._run_id = run_id
        self._event_sink = event_sink
        self._critic = critic
        self._max_retries = max_retries

    def run(
        self,
        stage: str,
        produce: Callable[[ReviewResult | None], T],
        review: Callable[[T, int], ReviewResult] | None = None,
        *,
        on_review: Callable[[ReviewResult], None] | None = None,
    ) -> T:
        started_at = perf_counter()
        self._event_sink.emit(self._run_id, "step_started", stage=stage)
        value = produce(None)
        if self._critic is None or review is None:
            self._event_sink.emit(
                self._run_id,
                "step_finished",
                stage=stage,
                status="completed",
                duration_seconds=round(perf_counter() - started_at, 3),
            )
            return value

        for attempt in range(self._max_retries + 1):
            result = review(value, attempt + 1) if len(signature(review).parameters) >= 2 else review(value)  # type: ignore[call-arg]
            if on_review:
                on_review(result)
            if result.accepted:
                self._event_sink.emit(
                    self._run_id,
                    "step_finished",
                    stage=stage,
                    status="completed",
                    duration_seconds=round(perf_counter() - started_at, 3),
                )
                return value
            if attempt >= self._max_retries:
                self._event_sink.emit(self._run_id, "critic_unresolved", stage=stage, attempts=attempt + 1)
                self._event_sink.emit(
                    self._run_id,
                    "step_finished",
                    stage=stage,
                    status="failed",
                    duration_seconds=round(perf_counter() - started_at, 3),
                )
                raise AgentOutputError(
                    f"critic rejected {stage} after {attempt + 1} attempts: "
                    + "; ".join(result.objections)
                )
            self._event_sink.emit(
                self._run_id,
                "critic_retry",
                stage=stage,
                attempt=attempt + 1,
                objections=list(result.objections),
                required_changes=list(result.required_changes),
            )
            value = produce(result)

        raise AssertionError("unreachable")

