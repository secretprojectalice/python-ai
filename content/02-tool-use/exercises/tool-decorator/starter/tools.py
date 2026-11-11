"""Lesson 2.1's library tools, now declared with @tool. Given: you don't need to edit this file.

Compare with 2.1: no hand-written schemas, and no hand-written checks for `limit` or the date
format. The type hints say what's valid, and Tool.run() checks it before the function runs.
"""

from datetime import date
from typing import Annotated

from pydantic import Field

from library import PAPERS
from toolkit import ToolError, tool


def _line(paper: dict[str, str | int]) -> str:
    return f"[{paper['id']}] {paper['title']} ({paper['year']})"


@tool
def search_papers(query: str, limit: Annotated[int, Field(ge=1, le=10)] = 5) -> str:
    """Search the paper library by keywords. A paper matches when every word appears in its
    title or summary. Returns one line per paper, newest first: [paper-id] Title (year).

    Use this when you need papers on a topic; then call get_paper with an id for details.

    Args:
        query: One to three keywords, for example 'agent memory'.
        limit: Most results to return, 1 to 10.
    """
    words = query.lower().split()
    hits = [p for p in PAPERS if all(w in f"{p['title']} {p['summary']}".lower() for w in words)]
    if not hits:
        return f"No papers match '{query}'. Try fewer or more general words."
    hits.sort(key=lambda p: str(p["id"]))
    hits.sort(key=lambda p: int(p["year"]), reverse=True)
    return "\n".join(_line(p) for p in hits[:limit])


@tool
def get_paper(paper_id: str) -> str:
    """Get one paper's title, year, authors, the date it was added and its summary.

    Use this when you have a paper id from search_papers or list_new_papers and need to know
    what the paper says.

    Args:
        paper_id: A paper id from search results, for example 'react-2022'.
    """
    paper = next((p for p in PAPERS if p["id"] == paper_id), None)
    if paper is None:
        raise ToolError(f"No paper with id '{paper_id}'. Use search_papers to find paper ids.")
    summary = str(paper["summary"])
    if len(summary) > 300:
        summary = summary[:300] + "... [truncated]"
    return "\n".join([_line(paper), f"Authors: {paper['authors']}", f"Added: {paper['added']}", summary])


@tool
def list_new_papers(since: date) -> str:
    """List papers added to the library on or after a date, most recently added first.

    Use this when the question is about new or recent additions to the library.

    Args:
        since: The earliest date added, for example 2026-03-01.
    """
    new = [p for p in PAPERS if str(p["added"]) >= since.isoformat()]
    if not new:
        return f"No papers added since {since.isoformat()}."
    new.sort(key=lambda p: str(p["id"]))
    new.sort(key=lambda p: str(p["added"]), reverse=True)
    return "\n".join(f"{_line(p)}, added {p['added']}" for p in new)


TOOLS = [search_papers, get_paper, list_new_papers]
