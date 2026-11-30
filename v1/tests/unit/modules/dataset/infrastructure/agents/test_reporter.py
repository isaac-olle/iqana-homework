import json

from fakes import FakeLLM
from iqana.modules.dataset.infrastructure.agents.reporter_adapter import REPORTER_SYSTEM, LLMReporterAdapter
from iqana.modules.dataset.domain.market import DataAnalysis, InsightReport, MarketContext, MetricMatrix, ResearchPlan


def test_reporter_returns_structured_report():
    response = json.dumps({
        "executive_summary": "summary",
        "context": "context",
        "metrics_summary": "metrics",
        "prediction_and_signal": "up / buy",
        "analysis": "analysis",
        "risks_and_limitations": ["risk"],
        "follow_up": ["follow up"],
    })
    context = MarketContext("up", (), "", "", ())
    plan = ResearchPlan(("q",), ("BTCUSDT",), ("return_7d",), ("7d",), {}, ())
    metrics = MetricMatrix(())
    analysis = DataAnalysis("up", True, 0.7, "", (), (), ())
    insights = InsightReport("headline", (), "signal", (), (), (), ())

    report = LLMReporterAdapter(FakeLLM(response)).run(context, plan, metrics, analysis, insights)

    assert report.executive_summary == "summary"
