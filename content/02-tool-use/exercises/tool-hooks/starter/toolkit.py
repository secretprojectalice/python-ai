"""Tools, hook types and decisions. Given: you don't need to edit this file."""

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any, Protocol


class ToolUse(Protocol):
    """What run_with_hooks needs from a tool_use block (the SDK's ToolUseBlock has these)."""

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
    fn: Callable[..., Any]
    read_only: bool = False  # safe default: treat a tool as a write unless it only reads

    def spec(self) -> dict[str, Any]:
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


# --- What a before-hook can decide ----------------------------------------------------------


@dataclass(frozen=True)
class Deny:
    """Don't run the tool; the model gets the reason as an error result."""

    reason: str


@dataclass(frozen=True)
class Ask:
    """Run the tool only if a human approves; the question is shown to them."""

    question: str


@dataclass(frozen=True)
class Modify:
    """Run the tool with this input instead (the whole input, not only the changed fields)."""

    new_input: dict[str, Any]


Decision = Deny | Ask | Modify | None  # None: no objection, carry on

# before(tool_name, tool_input) -> Decision
BeforeHook = Callable[[str, dict[str, Any]], Decision]
# after(tool_name, tool_input, result_text) -> new result text, or None to keep it
AfterHook = Callable[[str, dict[str, Any], str], str | None]
# approve(question) -> True if the human said yes
Approver = Callable[[str], bool]
