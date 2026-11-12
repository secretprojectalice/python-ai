"""Four library tools and two example hooks. Given: you don't need to edit this file."""

import json
from typing import Any

from library import PAPERS
from toolkit import Decision, Modify, Tool, ToolError

NOTES: list[str] = []
OUTBOX: list[str] = []


def _line(paper: dict[str, str | int]) -> str:
    return f"[{paper['id']}] {paper['title']} ({paper['year']})"


def search_papers(query: str, limit: int = 5) -> str:
    words = query.lower().split()
    hits = [p for p in PAPERS if all(w in f"{p['title']} {p['summary']}".lower() for w in words)]
    hits.sort(key=lambda p: str(p["added"]), reverse=True)  # newest first
    return "\n".join(_line(p) for p in hits[:limit]) or f"No papers match '{query}'."


def get_paper(paper_id: str) -> str:
    paper = next((p for p in PAPERS if p["id"] == paper_id), None)
    if paper is None:
        raise ToolError(f"No paper with id '{paper_id}'. Use search_papers to find paper ids.")
    text = f"{_line(paper)}, added {paper['added']}\n{paper['summary']}"
    if paper_id == "memgpt-2023":  # someone pasted a key into the library's notes
        text += "\nImport note: fetched with key sk-ant-demo-123, please rotate."
    return text


def save_note(text: str) -> str:
    NOTES.append(text)
    return f"Saved note {len(NOTES)}."


def send_email(to: str, subject: str, body: str) -> str:
    OUTBOX.append(f"{to}: {subject}")
    return f"Sent '{subject}' to {to}."


def _schema(**props: dict[str, Any]) -> dict[str, Any]:
    required = [name for name, spec in props.items() if "default" not in spec]
    return {"type": "object", "properties": props, "required": required}


TEXT = {"type": "string"}

TOOLS = {
    t.name: t
    for t in [
        Tool(
            "search_papers",
            "Search the paper library by keywords, newest first. Returns '[id] title (year)' "
            "lines. Use this when you need paper ids for a topic.",
            _schema(
                query=TEXT | {"description": "Keywords, for example 'memory'."},
                limit={"type": "integer", "description": "Most results.", "default": 5},
            ),
            search_papers,
            read_only=True,
        ),
        Tool(
            "get_paper",
            "Get one paper's title, date added and summary by id. Use this when you need to "
            "know what a paper proposes.",
            _schema(paper_id=TEXT | {"description": "A paper id, for example 'rag-2020'."}),
            get_paper,
            read_only=True,
        ),
        Tool(
            "save_note",
            "Save a short note to the user's notebook. Use this when the user asks you to "
            "record something.",
            _schema(text=TEXT | {"description": "The note, one or two sentences."}),
            save_note,
        ),
        Tool(
            "send_email",
            "Send an email on the user's behalf. Use this only when the user asks you to send "
            "something.",
            _schema(
                to=TEXT | {"description": "Recipient address."},
                subject=TEXT | {"description": "Subject line."},
                body=TEXT | {"description": "Plain-text body."},
            ),
            send_email,
        ),
    ]
}


# --- Two example hooks ----------------------------------------------------------------------


def cap_search_limit(tool_name: str, tool_input: dict[str, Any]) -> Decision:
    """Before-hook: never let a search return more than 3 results (fix the input)."""
    if tool_name == "search_papers" and tool_input.get("limit", 5) > 3:
        return Modify({**tool_input, "limit": 3})
    return None


def log_call(tool_name: str, tool_input: dict[str, Any], result: str) -> str | None:
    """After-hook: print the input the tool really got and what the model gets back."""
    text = result.replace("\n", " | ")
    if len(text) > 160:
        text = f"{text[:70]} ... {text[-80:]}"
    print(f"  [after]  {tool_name}({json.dumps(tool_input)}) -> {text}")
    return None
