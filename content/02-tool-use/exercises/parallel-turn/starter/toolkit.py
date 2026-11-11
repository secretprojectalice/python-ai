"""Tools for an async agent. Given: you don't need to edit this file."""

from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Any, Protocol


class ToolUse(Protocol):
    """What run_turn needs from a tool_use block (the SDK's ToolUseBlock has all of these)."""

    id: str
    name: str
    input: Any


class ToolError(Exception):
    """A tool failure explained for the model: the message is sent back unchanged."""


@dataclass
class Tool:
    name: str
    description: str
    input_schema: dict[str, Any]
    fn: Callable[..., Awaitable[Any]]
    read_only: bool = False  # safe default: treat a tool as a write unless it only reads
    timeout: float = 10.0  # seconds; used for read-only tools only

    def spec(self) -> dict[str, Any]:
        """The tool definition for the API."""
        return {
            "name": self.name,
            "description": self.description,
            "input_schema": self.input_schema,
        }


async def call_tool(tools: dict[str, Tool], block: ToolUse) -> dict[str, Any]:
    """Run one tool_use block and return its tool_result.

    Errors become results with "is_error": True, so this never raises. A timeout around it
    still works: cancellation isn't an error, so it isn't caught here.
    """
    result: dict[str, Any] = {"type": "tool_result", "tool_use_id": block.id}
    tool = tools.get(block.name)
    if tool is None:
        return result | {"content": f"Error: unknown tool '{block.name}'", "is_error": True}
    try:
        return result | {"content": str(await tool.fn(**block.input))}
    except ToolError as e:
        return result | {"content": str(e), "is_error": True}
    except Exception as e:
        return result | {"content": f"Error: {type(e).__name__}: {e}", "is_error": True}
