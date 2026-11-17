"""Context tools from lessons 3.2 to 3.4. Given: you don't need to edit this file."""

from typing import Any

from anthropic import Anthropic
from anthropic.types import Usage

# USD per million tokens: (input, output, cache read). A cache write costs
# CACHE_WRITE_MULTIPLIER times the input price (5-minute cache).
PRICES: dict[str, tuple[float, float, float]] = {
    "claude-haiku-5-5": (0.10, 0.50, 0.01),
    "claude-sonnet-5-5": (2.00, 10.00, 0.20),
    "claude-opus-5-5": (4.00, 20.00, 0.20),
}
CACHE_WRITE_MULTIPLIER = 1.25

PLACEHOLDER = "[cleared: call {tool} again if you need this]"
SUMMARY_HEADER = "Summary of the session so far:"
SUMMARY_PROMPT = (
    "Stop for a moment and summarize this session for yourself, in at most ten lines: the "
    "questions asked, what you found for each (with the ids of the documents you read, in "
    "square brackets), any notes you saved, and anything left open. Don't call any tools."
)


def context_size(usage: Usage) -> int:
    """The whole input of one call (lesson 3.2): uncached + written + read."""
    return (
        usage.input_tokens
        + (usage.cache_creation_input_tokens or 0)
        + (usage.cache_read_input_tokens or 0)
    )


def call_cost(model: str, usage: Usage) -> float:
    """One call's cost in USD, cached tokens included (lesson 3.2)."""
    input_price, output_price, read_price = PRICES[model]
    total = (
        usage.input_tokens * input_price
        + (usage.cache_creation_input_tokens or 0) * input_price * CACHE_WRITE_MULTIPLIER
        + (usage.cache_read_input_tokens or 0) * read_price
        + usage.output_tokens * output_price
    )
    return total / 1_000_000


def clear_old_results(messages: list[dict[str, Any]], keep_last: int) -> list[dict[str, Any]]:
    """A new list in which all tool results but the newest keep_last are placeholders (3.3).

    The messages you pass in, and their dicts, stay as they were.
    """
    names = {
        block["id"]: block["name"]
        for message in messages
        if message["role"] == "assistant" and isinstance(message["content"], list)
        for block in message["content"]
        if block["type"] == "tool_use"
    }
    total = sum(
        1
        for message in messages
        if isinstance(message["content"], list)
        for block in message["content"]
        if block["type"] == "tool_result"
    )
    to_clear = max(0, total - keep_last)
    cleared = []
    for message in messages:
        if message["role"] != "user" or not isinstance(message["content"], list):
            cleared.append(message)
            continue
        content = []
        for block in message["content"]:
            if block["type"] == "tool_result" and to_clear > 0:
                block = {**block, "content": PLACEHOLDER.format(tool=names[block["tool_use_id"]])}
                to_clear -= 1
            content.append(block)
        cleared.append({**message, "content": content})
    return cleared


def summarize(
    client: Anthropic,
    model: str,
    system: list[dict[str, Any]],
    tool_specs: list[dict[str, Any]],
    messages: list[dict[str, Any]],
) -> tuple[str, Usage]:
    """The summary call (lesson 3.4) over a whole session: returns (summary, usage).

    Between questions the history ends with the assistant's answer, so the instruction can
    go in a new user message. The usage is there so you can count the call's cost.
    """
    response = client.messages.create(
        model=model,
        max_tokens=1024,
        system=system,  # type: ignore[arg-type]
        tools=tool_specs,  # type: ignore[arg-type]
        messages=[*messages, {"role": "user", "content": SUMMARY_PROMPT}],  # type: ignore[list-item]
        tool_choice={"type": "none"},
        cache_control={"type": "ephemeral"},
    )
    summary = "".join(block.text for block in response.content if block.type == "text")
    return summary, response.usage
