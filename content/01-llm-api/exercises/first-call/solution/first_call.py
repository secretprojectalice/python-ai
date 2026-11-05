"""One question to Claude: the answer's text, why it stopped, and what it cost."""

from dataclasses import dataclass

from anthropic import Anthropic

# USD per million tokens: (input, output)
PRICES: dict[str, tuple[float, float]] = {
    "claude-haiku-5-5": (0.10, 0.50),
    "claude-sonnet-5-5": (2.00, 10.00),
    "claude-opus-5-5": (4.00, 20.00),
}


@dataclass
class Answer:
    text: str
    stop_reason: str
    model: str
    input_tokens: int
    output_tokens: int


def ask(client: Anthropic, question: str, *, model: str, max_tokens: int = 500) -> Answer:
    """Send `question` as a single user message and summarise the response."""
    response = client.messages.create(
        model=model,
        max_tokens=max_tokens,
        messages=[{"role": "user", "content": question}],
    )
    return Answer(
        text="".join(block.text for block in response.content if block.type == "text"),
        stop_reason=str(response.stop_reason),
        model=response.model,
        input_tokens=response.usage.input_tokens,
        output_tokens=response.usage.output_tokens,
    )


def cost_usd(answer: Answer) -> float:
    """What the call cost, from PRICES."""
    if answer.model not in PRICES:
        raise ValueError(f"no price for model '{answer.model}'")
    input_price, output_price = PRICES[answer.model]
    return (answer.input_tokens * input_price + answer.output_tokens * output_price) / 1_000_000
