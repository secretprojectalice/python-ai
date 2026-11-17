"""Search, then read (lesson 2.4). Given: your code from 2.4; you don't need to edit this file."""

import re
from typing import Any

from tools import Tool, ToolError
from sources import Source

PAGE_SIZE = 1000  # characters per page
SEARCH_LIMIT = 5


def paginate(text: str, page_size: int) -> list[str]:
    """Split text into pages of at most page_size characters, on paragraph boundaries.

    paginate("Aaaa aaaa.\n\nBbbb.\n\n" + "C" * 25, 20) == ["Aaaa aaaa.\n\nBbbb.", "C" * 20, "C" * 5]
    """
    # 1. Paragraphs are separated by blank lines; a paragraph longer than a page is cut.
    pieces = []
    for paragraph in re.split(r"\n\s*\n", text):
        paragraph = paragraph.strip()
        pieces += [paragraph[i : i + page_size] for i in range(0, len(paragraph), page_size)]
    # 2. Put each piece on the current page if it still fits (+ 2 for the "\n\n" between
    #    them); otherwise start a new page with it.
    pages: list[str] = []
    for piece in pieces:
        if pages and len(pages[-1]) + 2 + len(piece) <= page_size:
            pages[-1] += "\n\n" + piece
        else:
            pages.append(piece)
    return pages or [""]


def search(source: Source, query: str) -> str:
    """Up to SEARCH_LIMIT hits as numbered lines, under a line naming the source."""
    hits = source.search(query, SEARCH_LIMIT)
    lines = [f"Source: {source.name}"]
    if not hits:
        lines.append(f"No results for '{query}'. Try other words.")
    for i, hit in enumerate(hits, 1):
        lines += [f"{i}. [{hit.id}] {hit.title}", f"   {hit.snippet}"]
    return "\n".join(lines)


def read_document(source: Source, doc_id: str, page: int = 1) -> str:
    """One page of a document, with where it is and how to continue."""
    doc = source.fetch(doc_id)
    pages = paginate(doc.text, PAGE_SIZE)
    if not 1 <= page <= len(pages):
        raise ToolError(f"No page {page}: pages run from 1 to {len(pages)}.")
    last = page == len(pages)
    footer = (
        "[End of document.]" if last else f"[Call read_document with page={page + 1} for more.]"
    )
    return f"# {doc.title} (page {page} of {len(pages)})\n\n{pages[page - 1]}\n\n{footer}"


# --- The tool definitions ------------------------------------------------------------


def research_tools(source: Source) -> list[Tool]:
    where = "the web" if source.name == "tavily" else "a library of articles about AI agents"
    return [
        Tool(
            "search",
            f"Search {where}. Returns up to {SEARCH_LIMIT} results, each with an id, a title and "
            "a short snippet. Use this first, to find what to read; snippets are not enough to "
            "answer from.",
            _schema(
                query={
                    "type": "string",
                    "description": "Keywords, for example 'prompt caching cost'.",
                }
            ),
            lambda query: search(source, query),
            read_only=True,
        ),
        Tool(
            "read_document",
            f"Read a document found by search, {PAGE_SIZE} characters per page. The result says "
            "which page you got and how many there are. Use this when a search result looks "
            "relevant and you need its full text.",
            _schema(
                doc_id={
                    "type": "string",
                    "description": "The id from search, without the square brackets.",
                },
                page={
                    "type": "integer",
                    "description": "Page number, starting at 1.",
                    "default": 1,
                },
            ),
            lambda doc_id, page=1: read_document(source, doc_id, page),
            read_only=True,
        ),
    ]


def _schema(**props: dict[str, Any]) -> dict[str, Any]:
    required = [name for name, spec in props.items() if "default" not in spec]
    return {"type": "object", "properties": props, "required": required}
