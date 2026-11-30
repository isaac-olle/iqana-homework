import json
from datetime import datetime, timezone
from time import perf_counter

from agents import Agent, Runner

from iqana.shared.ports.agent_gateway import AgentExecution, AgentRequest, ModelUsage, T
from .model_cost import estimate_cost_usd


def model_pricing(raw: str | None) -> dict[str, dict[str, float]]:
    if not raw:
        return {}
    try:
        value = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise ValueError(
            "OPENAI_MODEL_PRICING must be valid JSON. In .env files, wrap the JSON value in single quotes."
        ) from exc
    if not isinstance(value, dict):
        raise ValueError("OPENAI_MODEL_PRICING must be a JSON object keyed by model name.")
    pricing = {}
    for model, rates in value.items():
        if not isinstance(rates, dict):
            raise ValueError(f"Pricing for {model!r} must be a JSON object.")
        normalized = {}
        for key in ("input_per_million_usd", "cached_input_per_million_usd",
                    "output_per_million_usd"):
            rate = rates.get(key)
            if rate is not None:
                if not isinstance(rate, (int, float)) or rate < 0:
                    raise ValueError(f"{key} for {model!r} must be a non-negative number.")
                normalized[key] = float(rate)
        if "input_per_million_usd" not in normalized or "output_per_million_usd" not in normalized:
            raise ValueError(f"Pricing for {model!r} requires input and output rates.")
        pricing[model] = normalized
    return pricing


class AgentsSDKGateway:
    def __init__(self, model: str, pricing: dict[str, dict[str, float]] | None = None):
        self.model = model
        self.pricing = pricing or {}

    async def run(self, request: AgentRequest[T]) -> AgentExecution[T]:
        started_at = datetime.now(timezone.utc)
        started = perf_counter()
        agent = Agent(name=request.name, model=self.model, instructions=request.instructions,
                      output_type=request.output_type)
        result = await Runner.run(agent, json.dumps(request.payload, ensure_ascii=False, default=str))
        usage = result.context_wrapper.usage
        input_tokens = int(usage.input_tokens or 0)
        output_tokens = int(usage.output_tokens or 0)
        cached_tokens = int(getattr(usage.input_tokens_details, "cached_tokens", 0) or 0)
        cost_usd = estimate_cost_usd(
            self.model, input_tokens=input_tokens, cached_input_tokens=cached_tokens,
            output_tokens=output_tokens, pricing=self.pricing)
        return AgentExecution(
            output=result.final_output,
            model=self.model,
            duration_ms=round((perf_counter() - started) * 1000, 2),
            money_usd=cost_usd,
            usage=ModelUsage(
                requests=int(usage.requests or 0),
                input=input_tokens,
                cached_input=cached_tokens,
                output=output_tokens,
                reasoning=int(getattr(usage.output_tokens_details, "reasoning_tokens", 0) or 0),
                total=int(usage.total_tokens or input_tokens + output_tokens)),
            started_at=started_at,
            started_counter=started)
