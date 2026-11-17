"""A research agent that reads several articles, and clears old tool results."""

from dataclasses import dataclass, field
from typing import Any

import anthropic
from anthropic.types import Usage

from tools import Tool, call_tool

SYSTEM_PROMPT = (
    "You are a research assistant. Search the library and read every article that is relevant "
    "to the question, then answer in at most five sentences, citing each document you used as "
    "its id in square brackets, for example [prompt-caching]. Before each tool call, write one "
    "sentence with what you learned from the last result: old results may be cleared."
)

# Given: demo-sized limits, so that clearing happens within a few pages. A real agent would
# clear at a much larger size, for example 100,000 tokens.
CLEAR_AT = 2000  # input tokens: clear once a request is bigger than this
KEEP_LAST = 2  # tool results that stay in full
PLACEHOLDER = "[cleared: call {tool} again if you need this]"


def context_size(usage: Usage) -> int:
    """Given: the whole input of one call (lesson 3.2): uncached + written + read."""
    return (
        usage.input_tokens
        + (usage.cache_creation_input_tokens or 0)
        + (usage.cache_read_input_tokens or 0)
    )


def count_cleared(messages: list[dict[str, Any]]) -> int:
    """Given: how many tool results in messages hold a placeholder."""
    return sum(
        1
        for message in messages
        if isinstance(message["content"], list)
        for block in message["content"]
        if block["type"] == "tool_result" and str(block["content"]).startswith("[cleared: ")
    )


@dataclass
class Call:
    context: int  # context_size of the call's request
    cleared: int  # tool results that were placeholders in that request


@dataclass
class Result:
    text: str
    calls: list[Call] = field(default_factory=list)


def clear_old_results(messages: list[dict[str, Any]], keep_last: int) -> list[dict[str, Any]]:
    tool_names = {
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
    to_clear = total - keep_last
    cleared = []
    for message in messages:
        if message["role"] != "user" or not isinstance(message["content"], list):
            cleared.append(message)
            continue
        content = []
        for block in message["content"]:
            if block["type"] == "tool_result" and to_clear > 0:
                tool = tool_names[block["tool_use_id"]]
                block = {**block, "content": PLACEHOLDER.format(tool=tool)}
                to_clear -= 1
            content.append(block)
        cleared.append({**message, "content": content})
    return cleared


def run_agent(
    client: anthropic.Anthropic, model: str, task: str, tools: list[Tool], max_turns: int = 12
) -> Result:
    by_name = {tool.name: tool for tool in tools}
    messages: list[dict[str, Any]] = [{"role": "user", "content": task}]
    system = [{"type": "text", "text": SYSTEM_PROMPT, "cache_control": {"type": "ephemeral"}}]
    result = Result(text="")
    for _ in range(max_turns):
        response = client.messages.create(
            model=model,
            max_tokens=1024,
            system=system,
            tools=[tool.spec() for tool in tools],
            messages=messages,
            cache_control={"type": "ephemeral"},
        )
        result.calls.append(Call(context_size(response.usage), count_cleared(messages)))
        # The blocks as plain dicts, so that every message in the list has the same shape.
        messages.append(
            {"role": "assistant", "content": [block.to_dict() for block in response.content]}
        )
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
        if context_size(response.usage) > CLEAR_AT:
            messages = clear_old_results(messages, KEEP_LAST)
    raise RuntimeError(f"No answer after {max_turns} model calls.")
