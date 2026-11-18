"""Given: an agent loop whose session starts with the memory index. You don't need to edit this."""

from pathlib import Path
from typing import Any

import anthropic

from memory import memory_tools, start_message
from tools import call_tool

SYSTEM_PROMPT = (
    "You are a helpful assistant for a software engineer learning to build AI agents. You "
    "have a long-term memory: a folder of short Markdown files that lasts between sessions. "
    "The first message lists what is in it. Read a file when it's relevant to the request. "
    "Save what the user asks you to remember, and stable facts about them and their work, "
    "one topic per file; update an existing file instead of writing a second one. Answer in "
    "at most four sentences."
)


def run_agent(
    client: anthropic.Anthropic, model: str, task: str, root: Path, max_turns: int = 8
) -> str:
    tools = {tool.name: tool for tool in memory_tools(root)}
    messages: list[dict[str, Any]] = [{"role": "user", "content": start_message(root, task)}]
    for _ in range(max_turns):
        response = client.messages.create(
            model=model,
            max_tokens=1024,
            system=SYSTEM_PROMPT,
            tools=[tool.spec() for tool in tools.values()],
            messages=messages,
        )
        messages.append({"role": "assistant", "content": response.content})
        if response.stop_reason != "tool_use":
            return "".join(b.text for b in response.content if b.type == "text")
        results = []
        for block in response.content:
            if block.type == "tool_use":
                content, is_error = call_tool(tools, block.name, block.input)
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
