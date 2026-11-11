"""Four library tools with simulated latency. Given: you don't need to edit this file.

Three only read; save_note writes. get_paper hangs on one paper, to show the timeout.
"""

import asyncio

from library import PAPERS
from toolkit import Tool, ToolError

NOTES: list[tuple[str, str]] = []  # (paper_id, note), in the order they were saved
SLOW_PAPER = "reflexion-2023"  # the catalog server never answers for this one


def _line(paper: dict[str, str | int]) -> str:
    return f"[{paper['id']}] {paper['title']} ({paper['year']})"


async def search_papers(query: str, limit: int = 3) -> str:
    await asyncio.sleep(1.0)  # a remote search API
    words = query.lower().split()
    hits = [p for p in PAPERS if all(w in f"{p['title']} {p['summary']}".lower() for w in words)]
    if not hits:
        return f"No papers match '{query}'. Try other words."
    return "\n".join(_line(p) for p in hits[:limit])


async def get_paper(paper_id: str) -> str:
    await asyncio.sleep(30 if paper_id == SLOW_PAPER else 0.8)
    paper = next((p for p in PAPERS if p["id"] == paper_id), None)
    if paper is None:
        raise ToolError(f"No paper with id '{paper_id}'. Use search_papers to find paper ids.")
    return f"{_line(paper)}\n{paper['summary']}"


async def save_note(paper_id: str, note: str) -> str:
    await asyncio.sleep(0.5)  # a write to a notes database
    NOTES.append((paper_id, note))
    return f"Saved note {len(NOTES)} for {paper_id}."


async def list_notes() -> str:
    await asyncio.sleep(0.3)
    if not NOTES:
        return "No notes yet."
    return "\n".join(f"{i}. [{pid}] {note}" for i, (pid, note) in enumerate(NOTES, 1))


def _schema(**props: str) -> dict[str, object]:
    return {
        "type": "object",
        "properties": {name: {"type": "string", "description": d} for name, d in props.items()},
        "required": list(props),
    }


TOOLS = {
    t.name: t
    for t in [
        Tool(
            "search_papers",
            "Search the paper library by keywords. Returns up to 3 lines of '[id] title (year)'. "
            "Use this when you need paper ids for a topic.",
            _schema(query="Keywords, for example 'memory'."),
            search_papers,
            read_only=True,
            timeout=3.0,
        ),
        Tool(
            "get_paper",
            "Get one paper's title and summary by id. Use this when you need to know what a "
            "paper proposes.",
            _schema(paper_id="A paper id from search_papers, for example 'rag-2020'."),
            get_paper,
            read_only=True,
            timeout=2.0,
        ),
        Tool(
            "save_note",
            "Save a one-sentence note about a paper to the notebook. Use this when the user "
            "asks you to record what you learned.",
            _schema(paper_id="The paper the note is about.", note="One sentence."),
            save_note,
            read_only=False,
        ),
        Tool(
            "list_notes",
            "List every note in the notebook, numbered in the order they were saved. Use this "
            "when you need to show or check the saved notes.",
            _schema(),
            list_notes,
            read_only=True,
            timeout=2.0,
        ),
    ]
}
