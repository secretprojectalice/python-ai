import json
import os
from pathlib import Path
from typing import Any

import httpx
import pytest
import tools
from agent import ToolError
from sources import CorpusSource, Document, Hit, TavilySource, make_source
from textcheck import check_text
from tools import read_document, search

BASE = "http://gateway:8001/tavily"
TOKEN = "run-token-123"


class FakeTavily:
    """Answers like Tavily and records every request."""

    def __init__(self, status: int = 200, body: Any = None) -> None:
        self.requests: list[httpx.Request] = []
        self.status = status
        self.body = body

    def handler(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        if self.body is not None:
            return httpx.Response(self.status, json=self.body)
        if request.url.path.endswith("/search"):
            return httpx.Response(
                200,
                json={
                    "query": "q",
                    "results": [
                        {
                            "title": "Prompt caching guide",
                            "url": "https://example.com/caching",
                            "content": "Caching reuses a prompt prefix.",
                            "score": 0.9,
                        },
                        {
                            "title": "Cost tips",
                            "url": "https://example.com/cost",
                            "content": "Cache reads cost less.",
                            "score": 0.7,
                        },
                    ],
                    "response_time": 0.5,
                },
            )
        return httpx.Response(
            200,
            json={
                "results": [{"url": "https://example.com/caching", "raw_content": "Full text."}],
                "failed_results": [],
            },
        )

    def source(self) -> TavilySource:
        return TavilySource(BASE, TOKEN, httpx.Client(transport=httpx.MockTransport(self.handler)))


class FakeSource:
    name = "corpus"

    def __init__(self, hits: list[Hit], text: str = "") -> None:
        self.hits = hits
        self.text = text
        self.searches: list[tuple[str, int]] = []

    def search(self, query: str, limit: int) -> list[Hit]:
        self.searches.append((query, limit))
        return self.hits[:limit]

    def fetch(self, doc_id: str) -> Document:
        if doc_id != "doc-1":
            raise ToolError(f"No document '{doc_id}'. Use search to find document ids.")
        return Document("doc-1", "A long document", self.text)


# --- TavilySource ---------------------------------------------------------------------------


def test_search_sends_the_request_tavily_expects() -> None:
    fake = FakeTavily()
    fake.source().search("prompt caching", 3)
    [request] = fake.requests
    assert request.method == "POST"
    assert str(request.url) == f"{BASE}/search"
    assert request.headers["authorization"] == f"Bearer {TOKEN}"
    assert json.loads(request.content) == {"query": "prompt caching", "max_results": 3}


def test_search_turns_results_into_hits() -> None:
    hits = FakeTavily().source().search("prompt caching", 3)
    assert hits == [
        Hit(
            "https://example.com/caching", "Prompt caching guide", "Caching reuses a prompt prefix."
        ),
        Hit("https://example.com/cost", "Cost tips", "Cache reads cost less."),
    ]


def test_fetch_sends_the_url_to_extract() -> None:
    fake = FakeTavily()
    fake.source().fetch("https://example.com/caching")
    [request] = fake.requests
    assert str(request.url) == f"{BASE}/extract"
    assert request.headers["authorization"] == f"Bearer {TOKEN}"
    assert json.loads(request.content) == {"urls": "https://example.com/caching"}


def test_fetch_uses_the_title_from_an_earlier_search() -> None:
    source = FakeTavily().source()
    source.search("prompt caching", 3)
    doc = source.fetch("https://example.com/caching")
    assert doc == Document("https://example.com/caching", "Prompt caching guide", "Full text.")


def test_fetch_without_a_search_uses_the_url_as_title() -> None:
    doc = FakeTavily().source().fetch("https://example.com/caching")
    assert doc.title == "https://example.com/caching"


def test_fetch_reports_a_page_that_could_not_be_read() -> None:
    body = {"results": [], "failed_results": [{"url": "https://x.dev", "error": "timeout"}]}
    with pytest.raises(ToolError) as e:
        FakeTavily(body=body).source().fetch("https://x.dev")
    check_text(str(e.value), "Could not read https://x.dev: timeout. Try another result.")


def test_an_http_error_becomes_a_tool_error() -> None:
    fake = FakeTavily(status=401, body={"detail": {"error": "Unauthorized: missing API key."}})
    with pytest.raises(ToolError) as e:
        fake.source().search("anything", 3)
    check_text(str(e.value), "Tavily search failed (401): Unauthorized: missing API key.")


# --- make_source ----------------------------------------------------------------------------


@pytest.fixture
def corpus_dir(tmp_path: Path) -> Path:
    (tmp_path / "caching.md").write_text("---\ntitle: Caching\ntags: [cost]\n---\nCache it.\n")
    return tmp_path


def test_tavily_when_both_variables_are_set(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("TAVILY_BASE_URL", BASE)
    monkeypatch.setenv("TAVILY_API_KEY", TOKEN)
    fake = FakeTavily()
    source = make_source(httpx.Client(transport=httpx.MockTransport(fake.handler)))
    assert source.name == "tavily"
    source.search("q", 1)
    assert str(fake.requests[0].url) == f"{BASE}/search", "use TAVILY_BASE_URL and the client"


def test_corpus_without_tavily(monkeypatch: pytest.MonkeyPatch, corpus_dir: Path) -> None:
    monkeypatch.delenv("TAVILY_BASE_URL", raising=False)
    monkeypatch.delenv("TAVILY_API_KEY", raising=False)
    monkeypatch.setenv("CORPUS_DIR", str(corpus_dir))
    source = make_source()
    assert source.name == "corpus"
    assert source.fetch("caching").title == "Caching", "use the folder in CORPUS_DIR"


def test_corpus_when_only_the_url_is_set(monkeypatch: pytest.MonkeyPatch, corpus_dir: Path) -> None:
    monkeypatch.setenv("TAVILY_BASE_URL", BASE)
    monkeypatch.delenv("TAVILY_API_KEY", raising=False)
    monkeypatch.setenv("CORPUS_DIR", str(corpus_dir))
    assert make_source().name == "corpus"


# --- the search tool ------------------------------------------------------------------------

HITS = [Hit(f"doc-{i}", f"Title {i}", f"Snippet {i}.") for i in range(1, 8)]


def test_search_output_format() -> None:
    source = FakeSource(HITS[:2])
    check_text(
        search(source, "agents"),
        "Source: corpus\n1. [doc-1] Title 1\n   Snippet 1.\n2. [doc-2] Title 2\n   Snippet 2.",
    )


def test_search_asks_for_five_hits() -> None:
    source = FakeSource(HITS)
    output = search(source, "agents")
    assert source.searches == [("agents", 5)]
    assert "5. [doc-5]" in output and "doc-6" not in output


def test_search_with_no_hits() -> None:
    check_text(
        search(FakeSource([]), "zebra"),
        "Source: corpus\nNo results for 'zebra'. Try other words.",
    )


def test_search_names_tavily_as_the_source() -> None:
    source = FakeSource(HITS[:1])
    source.name = "tavily"
    assert search(source, "x").startswith("Source: tavily\n")


# --- the read_document tool -----------------------------------------------------------------

PARAGRAPHS = [
    "Caching reuses the prompt prefix.",
    "Cache reads cost less.",
    "Changing the prefix breaks it.",
    "Put static content first.",
    "Caches expire after a while.",
]
LONG = FakeSource([], "\n\n".join(PARAGRAPHS))


@pytest.fixture(autouse=True)
def _small_pages(monkeypatch: pytest.MonkeyPatch) -> None:
    """Pages of 60 characters instead of 1000, so the texts below stay short."""
    monkeypatch.setattr(tools, "PAGE_SIZE", 60)


def test_first_page_says_how_to_continue() -> None:
    check_text(
        read_document(LONG, "doc-1"),
        "# A long document (page 1 of 3)\n"
        "\n"
        "Caching reuses the prompt prefix.\n"
        "\n"
        "Cache reads cost less.\n"
        "\n"
        "[Call read_document with page=2 for more.]",
    )


def test_middle_page_points_to_the_next() -> None:
    check_text(
        read_document(LONG, "doc-1", page=2),
        "# A long document (page 2 of 3)\n"
        "\n"
        "Changing the prefix breaks it.\n"
        "\n"
        "Put static content first.\n"
        "\n"
        "[Call read_document with page=3 for more.]",
    )


def test_last_page_says_it_is_the_end() -> None:
    check_text(
        read_document(LONG, "doc-1", page=3),
        "# A long document (page 3 of 3)\n\nCaches expire after a while.\n\n[End of document.]",
    )


@pytest.mark.parametrize("page", [0, 4])
def test_a_page_that_does_not_exist(page: int) -> None:
    with pytest.raises(ToolError) as e:
        read_document(LONG, "doc-1", page=page)
    check_text(str(e.value), f"No page {page}: pages run from 1 to 3.")


def test_an_unknown_document_error_passes_through() -> None:
    with pytest.raises(ToolError) as e:
        read_document(LONG, "nope")
    check_text(str(e.value), "No document 'nope'. Use search to find document ids.")


def test_corpus_search_and_read_work_together() -> None:
    source = CorpusSource(Path(os.environ.get("CORPUS_DIR", "/corpus")))
    output = search(source, "prompt caching")
    assert "[prompt-caching] " in output
    assert read_document(source, "prompt-caching").startswith("# ")
