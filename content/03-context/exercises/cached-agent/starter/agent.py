"""A research agent over the corpus. It works, but it never hits the prompt cache: fix that."""

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

import anthropic
from anthropic.types import Usage

from tools import Tool, call_tool

SYSTEM_PROMPT = (
    "You are a research assistant. Search the library, read the most relevant article, and "
    "answer in at most four sentences. Cite the document you used as its id in square "
    "brackets, for example [prompt-caching]."
)

# Given: USD per million tokens: (input, output, cache read). A cache write costs
# CACHE_WRITE_MULTIPLIER times the input price (5-minute cache).
PRICES: dict[str, tuple[float, float, float]] = {
    "claude-haiku-5-5": (0.10, 0.50, 0.01),
    "claude-sonnet-5-5": (2.00, 10.00, 0.20),
    "claude-opus-5-5": (4.00, 20.00, 0.20),
}
CACHE_WRITE_MULTIPLIER = 1.25


def clock() -> datetime:
    """Given: the current time. The tests replace it."""
    return datetime.now()


@dataclass
class Call:
    """One model call: its input tokens in three kinds, its output tokens and its cost."""

    uncached: int  # usage.input_tokens: input processed at full price
    cache_write: int  # usage.cache_creation_input_tokens: input written to the cache
    cache_read: int  # usage.cache_read_input_tokens: input read from the cache
    output: int
    cost_usd: float


@dataclass
class Result:
    text: str
    calls: list[Call] = field(default_factory=list)

    @property
    def cost_usd(self) -> float:
        return sum(call.cost_usd for call in self.calls)


def call_cost(model: str, usage: Usage) -> float:
    # TODO: the cost of one call in USD (see the task): uncached input at the input price,
    # cache writes at CACHE_WRITE_MULTIPLIER x the input price, cache reads at the cache
    # read price, output at the output price. The two cache fields can be None: count 0.
    raise NotImplementedError


def run_agent(
    client: anthropic.Anthropic, model: str, task: str, tools: list[Tool], max_turns: int = 8
) -> Result:
    by_name = {tool.name: tool for tool in tools}
    # TODO 1: read clock() once, here, and start the task message with the time instead:
    # "Current time: 2026-11-13 09:30" + a blank line + the task (see the task description).
    messages: list[dict[str, Any]] = [{"role": "user", "content": task}]
    result = Result(text="")
    for _ in range(max_turns):
        response = client.messages.create(
            model=model,
            max_tokens=1024,
            # TODO 2: the time makes the system prompt different on every call. Send only
            # SYSTEM_PROMPT, as a list with one text block that has a cache breakpoint.
            system=f"{SYSTEM_PROMPT}\n\nCurrent time: {clock():%Y-%m-%d %H:%M:%S}",
            tools=[tool.spec() for tool in tools],
            messages=messages,
            # TODO 3: turn on automatic caching for the growing conversation.
        )
        usage = response.usage
        result.calls.append(
            Call(
                uncached=usage.input_tokens,
                cache_write=usage.cache_creation_input_tokens or 0,
                cache_read=usage.cache_read_input_tokens or 0,
                output=usage.output_tokens,
                cost_usd=call_cost(model, usage),
            )
        )
        messages.append({"role": "assistant", "content": response.content})
        if response.stop_reason != "tool_use":
            result.text = "".join(b.text for b in response.content if b.type == "text")
            return result
        results = []
        for block in response.content:
            if block.type == "tool_use":
                content, is_error = call_tool(by_name, block.name, block.input)
                results.append(
                    {
                        "type": "tool_result",
                        "tool_use_id": block.id,
                        "content": content,
                        "is_error": is_error,
                    }
                )
        messages.append({"role": "user", "content": results})
    raise RuntimeError(f"No answer after {max_turns} model calls.")
