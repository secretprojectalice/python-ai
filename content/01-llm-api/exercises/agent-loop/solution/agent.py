"""The agent loop: let the model call tools until it can answer."""

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from anthropic import Anthropic


@dataclass
class Tool:
    name: str
    description: str
    input_schema: dict[str, Any]
    fn: Callable[..., Any]  # called as fn(**input)


@dataclass
class AgentResult:
    text: str  # the final answer's text
    stop_reason: str  # why the last response stopped (normally "end_turn")
    turns: int  # how many model calls the run took


class AgentError(Exception):
    """The agent did not finish within its turn limit."""


def run_agent(
    client: Anthropic,
    task: str,
    tools: list[Tool],
    *,
    model: str,
    max_turns: int = 5,
    max_tokens: int = 2000,
) -> AgentResult:
    """Run the task, executing the model's tool calls, until it stops asking for tools."""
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
    """One tool_result block; failures become error results the model can read."""
    result: dict[str, Any] = {"type": "tool_result", "tool_use_id": tool_use_id}
    if name not in by_name:
        return result | {"content": f"Error: unknown tool '{name}'", "is_error": True}
    try:
        return result | {"content": str(by_name[name].fn(**args))}
    except Exception as e:
        return result | {"content": f"Error: {type(e).__name__}: {e}", "is_error": True}
