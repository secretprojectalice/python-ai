"""Run me: a batch of tool calls like a model might request, run in parallel."""

import asyncio
import time

from agent_tools import ToolCall, run_tool_calls


async def search(query: str) -> str:
    await asyncio.sleep(0.5)  # a typical API call
    return f"3 results for {query!r}"


async def weather(city: str) -> str:
    await asyncio.sleep(0.4)
    return f"{city}: 14°C, cloudy"


async def slow_report(topic: str) -> str:
    await asyncio.sleep(5)  # hangs far too long
    return f"report on {topic}"


async def broken(**_: object) -> str:
    raise ConnectionError("upstream returned 503")


TOOLS = {"search": search, "weather": weather, "slow_report": slow_report, "broken": broken}

calls = [
    ToolCall("search", {"query": "agent memory"}),
    ToolCall("weather", {"city": "Kyiv"}),
    ToolCall("slow_report", {"topic": "MCP"}),
    ToolCall("broken"),
    ToolCall("translate", {"text": "hi"}),
    ToolCall("weather", {"city": "Lisbon"}),
]


async def main() -> None:
    start = time.perf_counter()
    results = await run_tool_calls(calls, TOOLS, timeout_s=1.0, max_concurrency=3)
    for call, result in zip(calls, results, strict=True):
        print(f"{call.name:<12} -> {result}")
    print(f"\n{len(calls)} calls in {time.perf_counter() - start:.2f}s (one after another would take ~6.3s)")


asyncio.run(main())
