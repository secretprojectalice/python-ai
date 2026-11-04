"""Token usage and cost. Prices: USD per million tokens, Anthropic first-party API (2026-10)."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Usage:
    input_tokens: int = 0
    output_tokens: int = 0
    cache_read_tokens: int = 0
    cache_write_tokens: int = 0

    @property
    def prompt_tokens(self) -> int:
        return self.input_tokens + self.cache_read_tokens + self.cache_write_tokens


@dataclass(frozen=True)
class Price:
    input: float
    output: float
    cache_read: float
    # Some models charge more above a prompt size (Haiku 5.5: prompts over 100K tokens).
    long_prompt_threshold: int | None = None
    long_input: float | None = None
    long_output: float | None = None


PRICES: dict[str, Price] = {
    "claude-opus-5-5": Price(input=4.00, output=20.00, cache_read=0.20),
    "claude-sonnet-5-5": Price(input=2.00, output=10.00, cache_read=0.20),
    "claude-haiku-5-5": Price(
        input=0.10,
        output=0.50,
        cache_read=0.01,  # ~0.1x input, the general cache-read rule
        long_prompt_threshold=100_000,
        long_input=0.50,
        long_output=2.50,
    ),
}
CACHE_WRITE_MULTIPLIER = 1.25  # 5-minute TTL writes


def cost_usd(model: str | None, usage: Usage) -> float | None:
    """Estimated cost; None for models without a known price."""
    price = PRICES.get(model or "")
    if price is None:
        return None
    input_rate, output_rate, cache_rate = price.input, price.output, price.cache_read
    if price.long_prompt_threshold and usage.prompt_tokens > price.long_prompt_threshold:
        input_rate = price.long_input or input_rate
        output_rate = price.long_output or output_rate
        cache_rate = input_rate * 0.1
    total = (
        usage.input_tokens * input_rate
        + usage.output_tokens * output_rate
        + usage.cache_read_tokens * cache_rate
        + usage.cache_write_tokens * input_rate * CACHE_WRITE_MULTIPLIER
    )
    return round(total / 1_000_000, 8)
