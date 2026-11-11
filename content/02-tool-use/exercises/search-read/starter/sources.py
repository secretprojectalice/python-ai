"""Where search results come from: the web through Tavily, or the bundled corpus."""

import os  # noqa: F401  (for make_source)
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Protocol

import httpx

from agent import ToolError


@dataclass
class Hit:
    id: str  # what read_document takes: a corpus document id, or a URL
    title: str
    snippet: str


@dataclass
class Document:
    id: str
    title: str
    text: str


class Source(Protocol):
    name: str  # "tavily" or "corpus"

    def search(self, query: str, limit: int) -> list[Hit]: ...

    def fetch(self, doc_id: str) -> Document: ...


# --- Given: the bundled corpus --------------------------------------------------------------

STOP_WORDS = {"and", "are", "for", "how", "the", "what", "when", "why", "with", "does", "do"}


class CorpusSource:
    """Keyword search over the Markdown articles in a folder (mounted at /corpus in runs)."""

    name = "corpus"

    def __init__(self, folder: Path) -> None:
        self.docs = {path.stem: _parse(path) for path in sorted(folder.glob("*.md"))}

    def search(self, query: str, limit: int) -> list[Hit]:
        words = [w for w in re.findall(r"\w+", query.lower()) if w not in STOP_WORDS]
        scored = []
        for doc in self.docs.values():
            text = f"{doc.title}\n{doc.text}".lower()
            score = sum(text.count(w) for w in words)
            if score:
                scored.append((-score, doc.id, doc))  # most matches first, then by id
        scored.sort(key=lambda s: (s[0], s[1]))
        return [Hit(doc.id, doc.title, _snippet(doc.text, words)) for _, _, doc in scored[:limit]]

    def fetch(self, doc_id: str) -> Document:
        if doc_id not in self.docs:
            raise ToolError(f"No document '{doc_id}'. Use search to find document ids.")
        return self.docs[doc_id]


def _parse(path: Path) -> Document:
    _, front, body = path.read_text().split("---\n", 2)
    title = re.search(r"^title:\s*(.+)$", front, re.MULTILINE)
    return Document(path.stem, title.group(1).strip() if title else path.stem, body.strip())


def _snippet(text: str, words: list[str], width: int = 240) -> str:
    """About `width` characters around the first matching word, on one line."""
    flat = " ".join(text.split())
    hits = [i for w in words if (i := flat.lower().find(w)) >= 0]
    start = max(0, min(hits, default=0) - width // 3)
    piece = flat[start : start + width]
    return ("..." if start > 0 else "") + piece + ("..." if start + width < len(flat) else "")


# --- Yours: Tavily through the platform proxy -----------------------------------------------


class TavilySource:
    """Web search and page reading with Tavily's /search and /extract endpoints."""

    name = "tavily"

    def __init__(self, base_url: str, api_key: str, http: httpx.Client | None = None) -> None:
        self.base_url = base_url  # TAVILY_BASE_URL, for example http://gateway:8001/tavily
        self.api_key = api_key  # TAVILY_API_KEY: in runs, a token the proxy swaps for your key
        self.http = http or httpx.Client(timeout=30)
        self.titles: dict[str, str] = {}  # url -> title, remembered from search results

    def search(self, query: str, limit: int) -> list[Hit]:
        # TODO: POST <base_url>/search with the JSON body {"query": query, "max_results": limit}
        # (see the task). Turn each result into a Hit, remember its title, and return them.
        raise NotImplementedError

    def fetch(self, doc_id: str) -> Document:
        # TODO: POST <base_url>/extract with {"urls": doc_id} and return a Document with the
        # page's raw_content. Raise ToolError when the page couldn't be read (see the task).
        raise NotImplementedError


def error_text(response: httpx.Response) -> str:
    """Given: the message from a Tavily error body {"detail": {"error": "..."}}, or the raw text."""
    try:
        body: Any = response.json()
        return str(body["detail"]["error"])
    except (ValueError, KeyError, TypeError):
        return response.text


def make_source(http: httpx.Client | None = None) -> Source:
    """Tavily when TAVILY_BASE_URL and TAVILY_API_KEY are both set, the corpus otherwise."""
    # TODO: read both variables from os.environ. Without them, use CorpusSource on the folder
    # in CORPUS_DIR (default "/corpus"). Pass `http` on to TavilySource.
    raise NotImplementedError
