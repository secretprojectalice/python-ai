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
    # TODO: send the task and the tool definitions; while the response's stop_reason is
    #       "tool_use", append the assistant's content unchanged, run every tool_use block
    #       and send all results back in one user message. Stop with AgentError after
    #       max_turns calls (see the task for the exact result and error formats).
    raise NotImplementedError
