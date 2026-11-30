from iqana.modules.dataset.application.analyze.reviewed_step_runner import StepRunner, WorkflowEventSink
from iqana.modules.dataset.domain.errors import AgentOutputError
from iqana.modules.dataset.domain.market import ReviewResult
from iqana.shared.application.ports import WorkflowEvent


class CollectingEventBus:
    def __init__(self):
        self.events = []

    def publish(self, event: WorkflowEvent):
        self.events.append(event)


def review(stage, accepted, objection=()):
    return ReviewResult(
        stage=stage,
        accepted=accepted,
        objections=tuple(objection),
        risks=(),
        required_changes=(),
    )


def test_step_runner_emits_start_and_finish_for_an_unreviewed_stage():
    bus = CollectingEventBus()
    runner = StepRunner("run-1", WorkflowEventSink(bus))

    result = runner.run("planner", lambda _feedback: "plan")

    assert result == "plan"
    assert [(event.name, event.data.get("stage"), event.data.get("status")) for event in bus.events] == [
        ("step_started", "planner", None),
        ("step_finished", "planner", "completed"),
    ]


def test_step_runner_records_rejection_retry_and_final_acceptance():
    bus = CollectingEventBus()
    runner = StepRunner("run-2", WorkflowEventSink(bus), critic=object(), max_retries=1)
    produced_feedback = []
    reviews = iter((review("insight_generator", False, ("add dates",)), review("insight_generator", True)))

    result = runner.run(
        "insight_generator",
        lambda feedback: produced_feedback.append(feedback) or f"version-{len(produced_feedback)}",
        lambda _value, _attempt: next(reviews),
    )

    assert result == "version-2"
    assert [event.name for event in bus.events] == [
        "step_started",
        "critic_retry",
        "step_finished",
    ]
    assert bus.events[1].data["attempt"] == 1
    assert bus.events[1].data["objections"] == ["add dates"]
    assert bus.events[-1].data["status"] == "completed"
    assert produced_feedback[1].objections == ("add dates",)


def test_step_runner_emits_unresolved_and_failed_events_after_retry_limit():
    bus = CollectingEventBus()
    runner = StepRunner("run-3", WorkflowEventSink(bus), critic=object(), max_retries=0)

    try:
        runner.run(
            "data_analyst",
            lambda _feedback: "analysis",
            lambda _value, _attempt: review("data_analyst", False, ("unsupported claim",)),
        )
    except AgentOutputError as exc:
        assert "critic rejected data_analyst" in str(exc)
    else:
        raise AssertionError("expected critic rejection to fail the stage")

    assert [event.name for event in bus.events] == [
        "step_started",
        "critic_unresolved",
        "step_finished",
    ]
    assert bus.events[-2].data["attempts"] == 1
    assert bus.events[-1].data["status"] == "failed"
