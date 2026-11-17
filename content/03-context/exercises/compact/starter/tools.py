"""Tools (lessons 2.1 to 2.4). Given: you don't need to edit this file."""

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any


class ToolError(Exception):
    """A tool failure explained for the model: the message is sent back unchanged."""


@dataclass
class Tool:
    name: str
    description: str
    input_schema: dict[str, Any]
    fn: Callable[..., Any]  # called as fn(**input)
    read_only: bool = False

    def spec(self) -> dict[str, Any]:
        """The definition the API expects (without the Python function)."""
        return {
            "name": self.name,
            "description": self.description,
            "input_schema": self.input_schema,
        }


def call_tool(tools: dict[str, Tool], name: str, args: dict[str, Any]) -> tuple[str, bool]:
    """Run one tool and return (content, is_error). Never raises."""
    tool = tools.get(name)
    if tool is None:
        return f"Error: unknown tool '{name}'", True
    try:
        return str(tool.fn(**args)), False
    except ToolError as e:
        return str(e), True
    except Exception as e:
        return f"Error: {type(e).__name__}: {e}", True
