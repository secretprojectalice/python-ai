"""Run a batch of tool calls concurrently: limited, with timeouts, in order, never raising."""

import asyncio  # noqa: F401  (you'll need it)
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from typing import Any

Tool = Callable[..., Awaitable[Any]]


@dataclass
class ToolCall:
    name: str
    args: dict[str, Any] = field(default_factory=dict)


async def run_tool_calls(
    calls: list[ToolCall],
    tools: dict[str, Tool],
    timeout_s: float,
    max_concurrency: int,
) -> list[str]:
    """One result string per call, in the same order as `calls`."""
    # TODO: run the calls concurrently (at most `max_concurrency` at once), each with a
    #       `timeout_s` deadline; turn unknown tools, timeouts and exceptions into
    #       "Error: ..." strings (see the task for the exact formats).
    raise NotImplementedError
