"""Run one turn's tool calls: reads together, writes alone, in the model's order."""

from typing import Any

from toolkit import Tool, ToolUse, call_tool  # noqa: F401  (call_tool is for run_turn)


def plan_batches(blocks: list[ToolUse], tools: dict[str, Tool]) -> list[list[ToolUse]]:
    """Split one turn's tool_use blocks into batches that are safe to run concurrently."""
    # TODO: walk the blocks in order. Consecutive read-only calls go into one batch; each call
    # to a tool with read_only=False gets a batch of its own. An unknown tool name counts as
    # read-only. Keep the blocks' order: joining the batches gives back the same list.
    raise NotImplementedError


async def run_turn(blocks: list[ToolUse], tools: dict[str, Tool]) -> list[dict[str, Any]]:
    """Run the blocks batch by batch and return one tool_result per block, in block order."""
    # TODO: run each batch from plan_batches concurrently, and start a batch only after the
    # previous one has finished. Run every call with call_tool. Give read-only calls their
    # tool's timeout; never time out a write. On a timeout, return the error result described
    # in the task.
    raise NotImplementedError
