from dataclasses import dataclass

CACHED_INPUT_FACTOR = 0.5


@dataclass(frozen=True)
class Price:
    input_per_million: float
    output_per_million: float


PRICES: dict[str, Price] = {
    "openai/gpt-oss-120b": Price(0.33, 0.71),
    "openai/gpt-oss-20b": Price(0.17, 0.36),
    "qwen/qwen3.8-27b": Price(0.80, 4.00),
}


def estimate_cost(
    model: str, prompt_tokens: int, cached_tokens: int, completion_tokens: int
) -> float:
    price = PRICES.get(model)
    if price is None:
        return 0.0
    cached = min(max(cached_tokens, 0), max(prompt_tokens, 0))
    fresh = max(prompt_tokens, 0) - cached
    input_cost = (fresh + cached * CACHED_INPUT_FACTOR) * price.input_per_million
    output_cost = max(completion_tokens, 0) * price.output_per_million
    return (input_cost + output_cost) / 1_000_000
