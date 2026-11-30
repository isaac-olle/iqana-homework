import unittest
import asyncio
from dataclasses import dataclass
from datetime import date, datetime, timezone

from pydantic import BaseModel

from iqana.modules.step.infrastructure.agents.reviewer_adapter import ReportReviewer
from iqana.modules.step.domain.step_result import StepResult
from iqana.shared.infrastructure.critic_adapter import CriticAdapter
from iqana.shared.infrastructure.critic_manager import CriticManager
from iqana.shared.infrastructure.reviewable_adapter import ReviewableAdapter
from iqana.modules.report.infrastructure.agent_call_runner import AgentCallRunner
from iqana.shared.ports.agent_gateway import AgentExecution, ModelUsage
from iqana.shared.ports.agent_results import Review, CriticStepResult, ReviewFailed


class Output(BaseModel):
    value: int


class FakeAgent(ReviewableAdapter):
    def __init__(self, call_runner, critic_manager):
        super().__init__(call_runner, critic_manager)
        self.revisions = []
        self.previous_results = []

    def build_input(self, request):
        return dict(request)

    async def ask(self, payload):
        self.revisions.append(payload["revision"])
        self.previous_results.append(payload.get("previous_result"))
        return AgentExecution(Output(value=len(self.revisions)), "test", 2.0, .001, ModelUsage(requests=1))


class FakeReviewer:
    name = "critic"

    def __init__(self):
        self.ratings = iter(["poor", "good"])

    async def review(self, request, candidate, agent_name, flavour, acceptance_threshold, attempt, run_id):
        rating = next(self.ratings)
        return AgentExecution(CriticStepResult(rating=rating, feedback="improve",
                                             attempt=attempt, status="completed",
                                             started_at=datetime.now(timezone.utc),
                                             finished_at=datetime.now(timezone.utc),
                                             duration_ms=1.0, cost_usd=.001,
                                             approved=rating == "good", acceptance_threshold="good"),
                              "test", 1.0, .001, ModelUsage(requests=1))


class Monitoring:
    def __init__(self):
        self.logs = []
        self.events = []

    def log(self, run_id, event, **data):
        self.logs.append((event, data))

    def publish(self, events):
        self.events.extend(events)


class AgentCallTest(unittest.IsolatedAsyncioTestCase):
    def build(self, critic=None, max_retries=4):
        monitor = Monitoring()
        call_runner = AgentCallRunner(monitor)
        manager = CriticManager(critic or FakeReviewer(), max_retries)
        return FakeAgent(call_runner, manager), manager, monitor

    async def execute(self, agent):
        return await agent.execute({}, run_id="same-report", agent_name="sample", flavour="sample")

    async def test_rejection_rebuilds_input_and_monitors_each_call(self):
        agent, manager, monitor = self.build()
        result = await self.execute(agent)
        self.assertEqual(result.output.value, 2)
        self.assertEqual([step.approved for step in result.critic_steps], [False, True])
        self.assertEqual(agent.revisions, ["", "improve"])
        self.assertEqual(agent.previous_results, [None, {"value": 1}])
        self.assertEqual(len(monitor.events), 4)
        self.assertEqual(manager.retries, {})

    async def test_first_acceptance_does_not_rebuild(self):
        critic = FakeReviewer()
        critic.ratings = iter(["good"])
        agent, manager, _ = self.build(critic)
        result = await self.execute(agent)
        self.assertEqual(agent.revisions, [""])
        self.assertEqual(len(result.critic_steps), 1)
        self.assertEqual(manager.retries, {})

    async def test_retry_limit_cleans_auxiliary_id(self):
        critic = FakeReviewer()
        critic.ratings = iter(["poor"] * 5)
        agent, manager, _ = self.build(critic)
        with self.assertRaises(ReviewFailed):
            await self.execute(agent)
        self.assertEqual(agent.revisions, [""] + ["improve"] * 4)
        self.assertEqual(manager.retries, {})

    async def test_model_error_propagates_without_review(self):
        class Unavailable(FakeAgent):
            async def ask(self, payload):
                raise RuntimeError("model unavailable")

        class CountingReviewer(FakeReviewer):
            reviews = 0

            async def review(self, *args, **kwargs):
                CountingReviewer.reviews += 1
                return await super().review(*args, **kwargs)

        monitor = Monitoring()
        manager = CriticManager(CountingReviewer(), 4)
        agent = Unavailable(AgentCallRunner(monitor), manager)
        with self.assertRaisesRegex(RuntimeError, "model unavailable"):
            await self.execute(agent)
        self.assertEqual(CountingReviewer.reviews, 0)
        self.assertEqual(len(monitor.events), 2)
        self.assertEqual(manager.retries, {})

    async def test_callback_failure_cleans_auxiliary_id(self):
        agent, manager, _ = self.build()
        def fail_rebuild(*args):
            raise RuntimeError("rebuild failed")

        agent._rebuild = fail_rebuild
        with self.assertRaisesRegex(RuntimeError, "rebuild failed"):
            await self.execute(agent)
        self.assertEqual(manager.retries, {})

    async def test_concurrent_steps_in_same_report_have_independent_retry_counters(self):
        critic = FakeReviewer()
        ready = asyncio.Event()
        entered = 0

        async def review(request, candidate, agent_name, flavour, threshold, attempt, run_id):
            nonlocal entered
            if attempt == 1:
                entered += 1
                if entered == 2:
                    self.assertEqual(len(manager.retries), 2)
                    ready.set()
                await ready.wait()
            rating = "good" if attempt == 2 else "poor"
            now = datetime.now(timezone.utc)
            return AgentExecution(CriticStepResult(
                status="completed", started_at=now, finished_at=now, duration_ms=1,
                cost_usd=0, attempt=attempt, rating=rating, feedback="improve",
                approved=rating == "good", acceptance_threshold=threshold),
                "test", 1, 0, ModelUsage(requests=1))

        critic.review = review
        first, manager, _ = self.build(critic, max_retries=1)
        second = FakeAgent(first.call_runner, manager)
        results = await asyncio.wait_for(
            asyncio.gather(self.execute(first), self.execute(second)), timeout=2)
        self.assertEqual([len(result.critic_steps) for result in results], [2, 2])
        self.assertEqual(manager.retries, {})

    async def test_cancellation_cleans_auxiliary_id(self):
        critic = FakeReviewer()
        entered = asyncio.Event()

        async def review(*args):
            entered.set()
            await asyncio.Event().wait()

        critic.review = review
        agent, manager, _ = self.build(critic)
        task = asyncio.create_task(self.execute(agent))
        await asyncio.wait_for(entered.wait(), timeout=2)
        self.assertEqual(len(manager.retries), 1)
        task.cancel()
        with self.assertRaises(asyncio.CancelledError):
            await task
        self.assertEqual(manager.retries, {})

    async def test_critic_returns_step_result_with_execution_metadata(self):
        @dataclass
        class Request:
            start: date
            evidence: list[dict]

        request = Request(date(2024, 1, 1), [{"value": 10}])
        candidate = Output(value=1)
        execution = AgentExecution(Review(rating="acceptable", feedback="  "),
                                   "test", 1.0, .001, ModelUsage(requests=1))
        class Gateway:
            requests = []

            async def run(self, request):
                self.requests.append(request)
                return execution

        gateway = Gateway()
        critic = CriticAdapter(gateway, "Review", {"different-flavour": "Check evidence"}, AgentCallRunner(Monitoring()))
        reviewer = ReportReviewer(critic)
        result = await reviewer.review(request, candidate, "sample", "different-flavour", "good", 2, "run")
        model_request = gateway.requests[0]
        self.assertEqual(model_request.payload["stage"], "sample")
        self.assertEqual(model_request.payload["inputs"],
                         {"start": "2024-01-01", "evidence": [{"value": 10}]})
        self.assertIsInstance(result.output, StepResult)
        self.assertEqual(result.output.attempt, 2)
        self.assertEqual(result.output.cost_usd, .001)
        self.assertEqual(result.output.status, "completed")
        self.assertGreaterEqual(result.output.finished_at, result.output.started_at)
        restored = CriticStepResult.model_validate_json(result.output.model_dump_json())
        self.assertEqual(restored, result.output)
        self.assertFalse(result.output.approved)
        self.assertIn("below", result.output.feedback)
        self.assertEqual(result.usage, execution.usage)
        self.assertTrue((await reviewer.review(request, candidate, "sample", "different-flavour", "acceptable", 3, "run")).output.approved)
