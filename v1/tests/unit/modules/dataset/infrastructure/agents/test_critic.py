import json

from fakes import FakeLLM
from iqana.modules.dataset.application.analyze import Analyze
from iqana.modules.dataset.infrastructure.agents.critic_adapter import CRITIC_SYSTEM, LLMCriticAdapter
from iqana.modules.dataset.domain.market import MarketContext, ResearchPlan, ReviewRequest, ReviewResult


def test_generic_critic_reviews_any_stage():
    request = ReviewRequest("planner", "select metrics", {"context": "x"}, {"plan": "y"}, ("grounded",))
    critic = LLMCriticAdapter(FakeLLM(json.dumps({"accepted": True, "objections": [], "risks": [], "required_changes": []})))

    result = critic.run(request)

    assert result.stage == "planner"
    assert result.accepted is True


def test_plan_review_shows_effective_price_registry_even_if_document_registry_is_empty():
    llm = FakeLLM(json.dumps({"accepted": True, "objections": [], "risks": [], "required_changes": []}))
    critic = LLMCriticAdapter(llm)
    context = MarketContext(
        current_regime="up",
        asset="BTCUSDT",
        series_type="price",
        input_profile={"document_profile": {"metric_registry": []}},
    )
    plan = ResearchPlan(
        questions=("How has price behaved?",),
        assets=("BTCUSDT",),
        metrics=("return_30d",),
        windows=("30d",),
        justification={"return_30d": "Measure the 30 day price move."},
        not_covered=(),
    )

    critic.review_plan("run-1", context, plan)

    request = json.loads(llm.calls[0][1])
    assert "return_30d" in request["input_data"]["allowed_registry"]["metrics"]
    assert "metric_registry" in request["input_data"]["context"]["input_profile"]["document_profile"]


def test_rejected_stage_is_retried_until_accepted():
    class SequenceCritic:
        def __init__(self):
            self.calls = 0

        def run(self, _request):
            self.calls += 1
            return ReviewResult("planner", self.calls > 1, ("needs more evidence",), (), ())

    critic = SequenceCritic()
    analyze = Analyze(None, None, critic=critic, max_critic_retries=2)
    produced = []

    value = analyze._run_reviewed(
        "run-1",
        "planner",
        lambda _feedback: produced.append("attempt") or "result",
        lambda value: critic.run(ReviewRequest("planner", "", {}, {"value": value}, ())),
        [],
    )

    assert value == "result"
    assert len(produced) == 2
    assert critic.calls == 2
