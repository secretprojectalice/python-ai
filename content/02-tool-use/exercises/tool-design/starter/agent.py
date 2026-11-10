"""The agent loop from lesson 1.4. Given: you don't need to edit this file.

One change: a tool can raise ToolError with a message written for the model. That message is
sent back as it is, with is_error. Any other exception becomes "Error: <Type>: <message>".
"""

import json
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from anthropic import Anthropic


@dataclass
class Tool:
    name: str
    description: str
    input_schema: dict[str, Any]
    fn: Callable[..., str]  # called as fn(**input)


class ToolError(Exception):
    """A tool failure explained for the model: the message is sent back unchanged."""


@dataclass
class AgentResult:
    text: str
    stop_reason: str
    turns: int


class AgentError(Exception):
    """The agent did not finish within its turn limit."""


def run_agent(
    client: Anthropic,
    task: str,
    tools: list[Tool],
    *,
    model: str,
    max_turns: int = 6,
    max_tokens: int = 2000,
) -> AgentResult:
    by_name = {tool.name: tool for tool in tools}
    specs = [
        {"name": t.name, "description": t.description, "input_schema": t.input_schema} for t in tools
    ]
    messages: list[dict[str, Any]] = [{"role": "user", "content": task}]
    for turn in range(1, max_turns + 1):
        response = client.messages.create(
            model=model,
            max_tokens=max_tokens,
            tools=specs,  # type: ignore[arg-type]
            messages=messages,  # type: ignore[arg-type]
        )
        messages.append({"role": "assistant", "content": response.content})
        if response.stop_reason != "tool_use":
            text = "".join(block.text for block in response.content if block.type == "text")
            return AgentResult(text=text, stop_reason=str(response.stop_reason), turns=turn)
        results = [
            run_tool(by_name, block.id, block.name, block.input)
            for block in response.content
            if block.type == "tool_use"
        ]
        messages.append({"role": "user", "content": results})
    raise AgentError(f"no final answer after {max_turns} turns")


def run_tool(by_name: dict[str, Tool], tool_use_id: str, name: str, args: Any) -> dict[str, Any]:
    result: dict[str, Any] = {"type": "tool_result", "tool_use_id": tool_use_id}
    if name not in by_name:
        result |= {"content": f"Error: unknown tool '{name}'", "is_error": True}
    else:
        try:
            result |= {"content": str(by_name[name].fn(**args))}
        except ToolError as e:
            result |= {"content": str(e), "is_error": True}
        except Exception as e:
            result |= {"content": f"Error: {type(e).__name__}: {e}", "is_error": True}
    _show(name, args, result)
    return result


def _show(name: str, args: Any, result: dict[str, Any]) -> None:
    """Print each call and what the model got back, so you can see your tools from its side."""
    text = result["content"]
    preview = text if len(text) <= 300 else f"{text[:300]}... ({len(text)} characters)"
    marker = "ERROR " if result.get("is_error") else ""
    print(f"  [tool] {name}({json.dumps(args)})")
    print("         " + marker + preview.replace("\n", "\n         "))
