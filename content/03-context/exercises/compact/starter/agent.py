"""A research agent that reads several articles. Its context grows with every turn: compact it."""

from dataclasses import dataclass, field
from typing import Any

import anthropic
from anthropic.types import Usage

from tools import Tool, call_tool

SYSTEM_PROMPT = (
    "You are a research assistant. Search the library and read every article that is relevant "
    "to the question, then answer in at most five sentences, citing each document you used as "
    "its id in square brackets, for example [prompt-caching]. Before each tool call, write one "
    "sentence with what you learned from the last result."
)

# Given: demo-sized limits, so that compaction happens within a few pages. A real agent would
# compact at a much larger size, for example 100,000 tokens.
COMPACT_AT = 2000  # input tokens: compact once a request is bigger than this
KEEP_TURNS = 2  # the newest assistant turns that stay word for word

# Given: the instruction for the summary call, and the header of the summary in the new history.
SUMMARY_PROMPT = (
    "Stop the research for a moment and summarize the work so far for yourself, in at most "
    "eight lines: what you searched for, which documents you read and what each one says that "
    "matters for the question (with its id in square brackets), and what is still open. Don't "
    "call any tools."
)
SUMMARY_HEADER = "Summary of the work so far:"


def context_size(usage: Usage) -> int:
    """Given: the whole input of one call (lesson 3.2): uncached + written + read."""
    return (
        usage.input_tokens
        + (usage.cache_creation_input_tokens or 0)
        + (usage.cache_read_input_tokens or 0)
    )


def add_text(message: dict[str, Any], text: str) -> dict[str, Any]:
    """Given: a copy of a user message with a text block added at the end.

    add_text({"role": "user", "content": [result]}, "Hi")
        == {"role": "user", "content": [result, {"type": "text", "text": "Hi"}]}
    A message whose content is a string gets its text as the first block.
    """
    content = message["content"]
    blocks = [{"type": "text", "text": content}] if isinstance(content, str) else list(content)
    return {**message, "content": [*blocks, {"type": "text", "text": text}]}


@dataclass
class Call:
    context: int  # context_size of the call's request
    messages: int  # how many messages the request had


@dataclass
class Result:
    text: str
    calls: list[Call] = field(default_factory=list)


def find_cut(messages: list[dict[str, Any]], keep_turns: int) -> int:
    # TODO: the index of the keep_turns-th assistant message from the end: the kept tail
    # starts there. Return 1 if there are keep_turns or fewer assistant messages (see the task).
    raise NotImplementedError


def compact(
    client: anthropic.Anthropic,
    model: str,
    task: str,
    system: list[dict[str, Any]],
    tool_specs: list[dict[str, Any]],
    messages: list[dict[str, Any]],
    keep_turns: int,
) -> list[dict[str, Any]]:
    # TODO: summarize the messages before the cut with one model call, and return the new
    # history: one user message with the task and the summary, then the tail (see the task).
    raise NotImplementedError


def run_agent(
    client: anthropic.Anthropic, model: str, task: str, tools: list[Tool], max_turns: int = 12
) -> Result:
    by_name = {tool.name: tool for tool in tools}
    tool_specs = [tool.spec() for tool in tools]
    system = [{"type": "text", "text": SYSTEM_PROMPT, "cache_control": {"type": "ephemeral"}}]
    messages: list[dict[str, Any]] = [{"role": "user", "content": task}]
    result = Result(text="")
    for _ in range(max_turns):
        response = client.messages.create(
            model=model,
            max_tokens=1024,
            system=system,
            tools=tool_specs,
            messages=messages,
            cache_control={"type": "ephemeral"},
        )
        result.calls.append(Call(context_size(response.usage), len(messages)))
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
        # TODO: if this call's context was bigger than COMPACT_AT, compact the messages,
        # keeping the newest KEEP_TURNS assistant turns, and send the new history from now on.
    raise RuntimeError(f"No answer after {max_turns} model calls.")
