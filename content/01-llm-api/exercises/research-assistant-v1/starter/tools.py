"""Tools for the Research Assistant. v1: a notebook for findings (search arrives in Module 2)."""

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any


@dataclass
class Tool:
    name: str
    description: str
    input_schema: dict[str, Any]
    fn: Callable[..., Any]  # called as fn(**input)

    def spec(self) -> dict[str, Any]:
        """The definition the API expects (without the Python function)."""
        return {"name": self.name, "description": self.description, "input_schema": self.input_schema}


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
                description="Save a research finding to the session notebook. Use it when the user "
                "asks you to remember, note or save something. Overwrites a note with the same title.",
                input_schema={
                    "type": "object",
                    "properties": {
                        "title": {"type": "string", "description": "Short title, e.g. 'Agent memory types'"},
                        "text": {"type": "string", "description": "The finding, a few sentences or bullets"},
                    },
                    "required": ["title", "text"],
                },
                fn=self.save_note,
            ),
            Tool(
                name="list_notes",
                description="Read every note saved in this session. Use it before answering questions "
                "about earlier findings.",
                input_schema={"type": "object", "properties": {}},
                fn=self.list_notes,
            ),
        ]
