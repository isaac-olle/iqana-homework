"""Test adapter: fake LLM, offline and deterministic.

Returns the minimal valid JSON for each agent, so the whole pipeline
can run without network or key.
"""

import json

from iqana.shared.application.ports import AgentRequest


class MockAgentGateway:
    def run(self, request: AgentRequest) -> str:
        return self.complete(request.instructions, request.prompt)

    def complete(self, system: str, prompt: str) -> str:
        if "generic quality critic" in system.lower():
            return json.dumps(
                {
                    "accepted": True,
                    "objections": [],
                    "risks": [],
                    "required_changes": [],
                }
            )
        if "reporter" in system.lower():
            try:
                context = json.loads(prompt).get("context", {})
            except json.JSONDecodeError:
                context = {}
            trading = context.get("trade_signal_applicable", True)
            return json.dumps(
                {
                    "executive_summary": "[mock] report generated",
                    "context": "[mock] context",
                    "metrics_summary": "[mock] metrics",
                    "prediction_and_signal": "[mock] sideways, hold" if trading else None,
                    "analysis": "[mock] analysis",
                    "risks_and_limitations": ["mock output"],
                    "follow_up": ["run with a real model"],
                }
            )
        if "insight generator" in system.lower():
            return json.dumps(
                {
                    "headline": "[mock] context and signal synthesized",
                    "insights": [],
                    "signal_explanation": "[mock] no independent interpretation",
                    "contradictions": [],
                    "risks": ["mock output"],
                    "conditions_to_reconsider": [],
                    "follow_up_questions": [],
                }
            )
        if "data analyst" in system.lower():
            try:
                payload = json.loads(prompt)
            except json.JSONDecodeError:
                payload = {}
            available_metrics = [
                item for item in payload.get("metrics", [])
                if isinstance(item, dict) and item.get("available") and item.get("value") is not None
            ]
            trading = payload.get("context", {}).get("trade_signal_applicable", True)
            return json.dumps(
                {
                    "next_candle_prediction": "sideways" if trading else None,
                    "buy": False if trading else None,
                    "signal": "hold" if trading else None,
                    "confidence": 0.5,
                    "confidence_basis": "Mock response: no directional metric evidence was evaluated.",
                    "summary": "[mock] directional research signal: hold" if trading else "[mock] objective-specific on-chain assessment from the selected metrics",
                    "metric_interpretations": [
                        f"{item['metric']}: mock response for {item['window']} window."
                        for item in available_metrics
                    ],
                    "evidence": [],
                    "risks": ["mock output"],
                    "conditions": ["replace mock with a real model"],
                }
            )
        if "research planner" in system.lower():
            try:
                payload = json.loads(prompt)
            except json.JSONDecodeError:
                payload = {}
            market_context = payload.get("market_context", {})
            if market_context.get("series_type") == "on_chain":
                definitions = payload.get("registry", {}).get("metric_definitions", [])
                chosen: list[dict] = []
                seen_categories: set[str] = set()
                for item in definitions:
                    category = item.get("category")
                    if category in {"price reference", *seen_categories}:
                        continue
                    if item.get("metric", "").endswith("::latest"):
                        chosen.append(item)
                        seen_categories.add(category)
                    if len(chosen) == 3:
                        break
                return json.dumps({
                    "questions": [f"What does the {item['category']} evidence show?" for item in chosen],
                    "assets": payload.get("registry", {}).get("assets", ["BTCUSDT"]),
                    "metrics": [item["metric"] for item in chosen],
                    "windows": ["1d"],
                    "justification": {item["metric"]: item["meaning"] for item in chosen},
                    "not_covered": [],
                })
            return json.dumps(
                {
                    "questions": ["Quin és el règim actual?"],
                    "assets": ["BTCUSDT"],
                    "metrics": ["return_7d", "realized_vol_30d"],
                    "windows": ["7d", "30d"],
                    "justification": {
                        "return_7d": "mesura el moviment recent",
                        "realized_vol_30d": "mesura el risc recent",
                    },
                    "not_covered": [],
                }
            )
        if '"current_regime"' in system:
            try:
                profile = json.loads(prompt).get("dataset_profile", {})
            except json.JSONDecodeError:
                profile = {}
            if profile.get("series_type") == "on_chain":
                document = profile.get("document_profile", {})
                definitions = document.get("metric_registry", [])
                categories = list(dict.fromkeys(item.get("category") for item in definitions))
                covered = ", ".join(category for category in categories if category != "price reference")
                return json.dumps({
                    "dataset_understanding": f"[mock] daily Glassnode series with documented on-chain fields: {covered}",
                    "analysis_goal": f"[mock] describe on-chain conditions in the documented categories: {covered}",
                    "market_risk": {"scope": "on_chain", "level": "unknown", "rationale": "[mock] no calculated on-chain evidence reviewed", "confidence": "low"},
                    "trade_signal_applicable": False,
                    "research_questions": [f"What do the available {category} metrics indicate?" for category in categories if category != "price reference"][:4],
                    "current_regime": "unknown",
                    "observations": [],
                    "summary": "[mock] profiling identified available on-chain metric families",
                    "caveats": "[mock] descriptive only",
                })
            if profile.get("series_type") == "quote_volume":
                return json.dumps({
                    "dataset_understanding": "[mock] daily sampled quote-volume series",
                    "analysis_goal": "Describe activity shifts and assess activity risk from the sampled quote-volume series.",
                    "trade_signal_applicable": False,
                    "market_risk": {"scope": "activity", "level": "unknown", "rationale": "[mock] activity risk not evaluated", "confidence": "low"},
                    "research_questions": ["How did sampled activity change over recent and longer windows?", "Are activity spikes or contractions present?"],
                    "current_regime": "unknown",
                    "observations": [],
                    "summary": "[mock] descriptive volume analysis",
                    "caveats": "Daily sample is not total daily volume.",
                })
            return json.dumps(
                {
                    "dataset_understanding": "[mock] daily price series",
                    "analysis_goal": "Describe historical price trend, reversals and volatility.",
                    "market_risk": {"scope": "price", "level": "moderate", "rationale": "[mock] limited price evidence", "confidence": "low"},
                    "trade_signal_applicable": False,
                    "research_questions": ["Has the price trend persisted or changed?", "How does recent volatility compare with the broader period?"],
                    "current_regime": "sideways",
                    "observations": [],
                    "summary": "[mock]",
                    "caveats": "",
                }
            )
        return json.dumps({"trend": "sideways", "levels": [], "events": [], "notes": "[mock]"})
