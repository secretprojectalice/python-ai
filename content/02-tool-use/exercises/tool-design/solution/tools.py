"""Three well-designed tools over the paper library.

The model sees only each tool's name, description and input_schema, never this code.
"""

from datetime import datetime

from agent import Tool, ToolError
from library import PAPERS

SUMMARY_LIMIT = 300


def _line(paper: dict[str, str | int]) -> str:
    return f"[{paper['id']}] {paper['title']} ({paper['year']})"


def search_papers(query: str, limit: int = 5) -> str:
    if not 1 <= limit <= 10:
        raise ToolError(f"limit must be between 1 and 10; got {limit}.")
    words = query.lower().split()
    hits = [
        p for p in PAPERS if all(w in f"{p['title']} {p['summary']}".lower() for w in words)
    ]
    if not hits:
        return f"No papers match '{query}'. Try fewer or more general words."
    hits.sort(key=lambda p: str(p["id"]))
    hits.sort(key=lambda p: int(p["year"]), reverse=True)  # stable: newest first, then by id
    return "\n".join(_line(p) for p in hits[:limit])


def get_paper(paper_id: str) -> str:
    paper = next((p for p in PAPERS if p["id"] == paper_id), None)
    if paper is None:
        raise ToolError(f"No paper with id '{paper_id}'. Use search_papers to find paper ids.")
    summary = str(paper["summary"])
    if len(summary) > SUMMARY_LIMIT:
        summary = summary[:SUMMARY_LIMIT] + "... [truncated]"
    return "\n".join(
        [_line(paper), f"Authors: {paper['authors']}", f"Added: {paper['added']}", summary]
    )


def list_new_papers(since: str) -> str:
    try:
        day = datetime.strptime(since, "%Y-%m-%d").date()
    except ValueError:
        raise ToolError(
            f"since must be a date in YYYY-MM-DD format, for example 2026-03-01; got '{since}'."
        ) from None
    new = [p for p in PAPERS if str(p["added"]) >= day.isoformat()]
    if not new:
        return f"No papers added since {since}."
    new.sort(key=lambda p: str(p["id"]))
    new.sort(key=lambda p: str(p["added"]), reverse=True)  # stable: newest first, then by id
    return "\n".join(f"{_line(p)}, added {p['added']}" for p in new)


TOOLS = [
    Tool(
        name="search_papers",
        description=(
            "Search the paper library by keywords. A paper matches when every word appears in "
            "its title or summary. Returns one line per paper, newest first: "
            "[paper-id] Title (year). Use this when you need papers on a topic; then call "
            "get_paper with an id to read the details."
        ),
        input_schema={
            "type": "object",
            "properties": {
                "query": {
                    "type": "string",
                    "description": "One to three keywords, for example 'agent memory'.",
                },
                "limit": {
                    "type": "integer",
                    "description": "Most results to return, 1 to 10. Default 5.",
                },
            },
            "required": ["query"],
        },
        fn=search_papers,
    ),
    Tool(
        name="get_paper",
        description=(
            "Get one paper's title, year, authors, the date it was added and its summary. "
            "Use this when you have a paper id from search_papers or list_new_papers and need "
            "to know what the paper says."
        ),
        input_schema={
            "type": "object",
            "properties": {
                "paper_id": {
                    "type": "string",
                    "description": "A paper id from search results, for example 'react-2022'.",
                },
            },
            "required": ["paper_id"],
        },
        fn=get_paper,
    ),
    Tool(
        name="list_new_papers",
        description=(
            "List papers added to the library on or after a date, most recently added first: "
            "[paper-id] Title (year), added YYYY-MM-DD. "
            "Use this when the question is about new or recent additions to the library."
        ),
        input_schema={
            "type": "object",
            "properties": {
                "since": {
                    "type": "string",
                    "description": "A date in YYYY-MM-DD format, for example 2026-03-01.",
                },
            },
            "required": ["since"],
        },
        fn=list_new_papers,
    ),
]
