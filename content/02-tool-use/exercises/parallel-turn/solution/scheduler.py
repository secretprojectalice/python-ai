"""Run one turn's tool calls: reads together, writes alone, in the model's order."""

import asyncio
from typing import Any

from toolkit import Tool, ToolUse, call_tool


def _read_only(block: ToolUse, tools: dict[str, Tool]) -> bool:
    tool = tools.get(block.name)
    return tool is None or tool.read_only  # an unknown tool only returns an error


def plan_batches(blocks: list[ToolUse], tools: dict[str, Tool]) -> list[list[ToolUse]]:
    """Split one turn's tool_use blocks into batches that are safe to run concurrently."""
    batches: list[list[ToolUse]] = []
    reads: list[ToolUse] = []
    for block in blocks:
        if _read_only(block, tools):
            reads.append(block)
            continue
        if reads:
            batches.append(reads)
            reads = []
        batches.append([block])
    if reads:
        batches.append(reads)
    return batches


async def _run_one(block: ToolUse, tools: dict[str, Tool]) -> dict[str, Any]:
    tool = tools.get(block.name)
    if tool is None or not tool.read_only:
        return await call_tool(tools, block)  # a write runs to the end
    try:
        async with asyncio.timeout(tool.timeout):
            return await call_tool(tools, block)
    except TimeoutError:
        return {
            "type": "tool_result",
            "tool_use_id": block.id,
            "content": f"Error: {block.name} timed out after {tool.timeout}s. "
            "Try again later or continue without this result.",
            "is_error": True,
        }


async def run_turn(blocks: list[ToolUse], tools: dict[str, Tool]) -> list[dict[str, Any]]:
    """Run the blocks batch by batch and return one tool_result per block, in block order."""
    results: list[dict[str, Any]] = []
    for batch in plan_batches(blocks, tools):
        results += await asyncio.gather(*(_run_one(block, tools) for block in batch))
    return results
