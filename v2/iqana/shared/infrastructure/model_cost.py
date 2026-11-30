"""Token-based model cost estimation for monitoring and gateways."""


def estimate_cost_usd(model: str, *, input_tokens: int, cached_input_tokens: int,
                      output_tokens: int,
                      pricing: dict[str, dict[str, float]]) -> float | None:
    rates = pricing.get(model)
    if rates is None:
        return None
    uncached_tokens = max(input_tokens - cached_input_tokens, 0)
    cached_rate = rates.get("cached_input_per_million_usd", rates["input_per_million_usd"])
    cost = (
        uncached_tokens * rates["input_per_million_usd"]
        + cached_input_tokens * cached_rate
        + output_tokens * rates["output_per_million_usd"]
    ) / 1_000_000
    return round(cost, 10)
