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
    # TODO: call client.messages.create(...), then build an Answer from the response:
    #       all text blocks joined together, the stop reason, the model and the token usage.
    raise NotImplementedError


def cost_usd(answer: Answer) -> float:
    """What the call cost, from PRICES."""
    # TODO: look up the answer's model in PRICES (ValueError if it's not there) and add up
    #       input and output tokens times their price per million.
    raise NotImplementedError
