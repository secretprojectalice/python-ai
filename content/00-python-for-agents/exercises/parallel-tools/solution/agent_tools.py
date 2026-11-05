"""Run a batch of tool calls concurrently: limited, with timeouts, in order, never raising."""

import asyncio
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
    limit = asyncio.Semaphore(max_concurrency)

    async def run_one(call: ToolCall) -> str:
        if call.name not in tools:
            return f"Error: unknown tool '{call.name}'"
        async with limit:
            try:
                async with asyncio.timeout(timeout_s):
                    return str(await tools[call.name](**call.args))
            except TimeoutError:
                return f"Error: timed out after {timeout_s}s"
            except Exception as e:
                return f"Error: {type(e).__name__}: {e}"

    return list(await asyncio.gather(*(run_one(call) for call in calls)))
