"""Tools for the Research Assistant. Given: you don't need to edit this file.

v2 added `read_only` to Tool, the hook types from lesson 2.5, and call_tool, which runs one
tool and turns its errors into results. The notebook is the one from v1. New in v5: a tool may
return a list of content blocks (search_result blocks, lesson 5.4); call_tool passes it through.
"""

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
    fn: Callable[..., Any]  # called as fn(**input)
    read_only: bool = False  # safe default: treat a tool as a write unless it only reads

    def spec(self) -> dict[str, Any]:
        """The definition the API expects (without the Python function)."""
        return {
            "name": self.name,
            "description": self.description,
            "input_schema": self.input_schema,
        }


Content = str | list[dict[str, Any]]  # text, or content blocks such as search_result blocks


def call_tool(tools: dict[str, Tool], name: str, args: dict[str, Any]) -> tuple[Content, bool]:
    """Run one tool and return (content, is_error). Never raises.

    A list of content blocks is passed through unchanged; anything else becomes text.
    """
    tool = tools.get(name)
    if tool is None:
        return f"Error: unknown tool '{name}'", True
    try:
        result = tool.fn(**args)
        return (result if isinstance(result, list) else str(result)), False
    except ToolError as e:
        return str(e), True
    except Exception as e:
        return f"Error: {type(e).__name__}: {e}", True


# --- Hooks (lesson 2.5) ---------------------------------------------------------------------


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
BeforeHook = Callable[[str, dict[str, Any]], Decision]  # (tool_name, tool_input)
AfterHook = Callable[[str, dict[str, Any], str], str | None]  # (name, input, result) -> new
Approver = Callable[[str], bool]  # question -> True if the human said yes


# --- The notebook (v1) ----------------------------------------------------------------------


class Notebook:
    """Notes kept for the current session."""

    def __init__(self) -> None:
        self.notes: dict[str, str] = {}

    def save_note(self, title: str, text: str) -> str:
        self.notes[title] = text
        return f"Saved note '{title}' ({len(self.notes)} notes in total)."

    def list_notes(self) -> str:
        if not self.notes:
            return "The notebook is empty."
        return "\n\n".join(f"## {title}\n{text}" for title, text in self.notes.items())

    def tools(self) -> list[Tool]:
        return [
            Tool(
                name="save_note",
                description="Save a research finding to the session notebook. Use it when the "
                "user asks you to remember, note or save something. Overwrites a note with the "
                "same title.",
                input_schema={
                    "type": "object",
                    "properties": {
                        "title": {"type": "string", "description": "Short title"},
                        "text": {"type": "string", "description": "The finding, with citations"},
                    },
                    "required": ["title", "text"],
                },
                fn=self.save_note,
            ),
            Tool(
                name="list_notes",
                description="Read every note saved in this session. Use it before answering "
                "questions about earlier findings.",
                input_schema={"type": "object", "properties": {}},
                fn=self.list_notes,
                read_only=True,
            ),
        ]
