from collections.abc import Callable
from dataclasses import fields
from pathlib import Path
from typing import Any

import anthropic
import library
import pytest
from assistant import SYSTEM_PROMPT, Reply, ResearchAssistant
from chunks import Chunk
from conftest import Replay
from embed import Kind
from grounded import GROUNDED_RULE, NOT_FOUND, to_search_results
from index import VectorIndex
from library import SEARCH_DESCRIPTION, SEARCH_SCHEMA, search_corpus_tool
from memory import MEMORY_RULE
from textcheck import check_text

ReplayFactory = Callable[..., Replay]


def fake_embed(texts: list[str], kind: Kind) -> list[list[float]]:
    """Three topics, one number each: how often the text says cache, tool and memory."""
    return [[float(t.count(w)) for w in ("cache", "tool", "memory")] for t in texts]


CACHING = Chunk(
    "caching#0", "caching", "Caching", "Intro", "Caching > Intro\n\nThe cache keeps a prefix."
)
NAMING = Chunk(
    "tools#0", "tools", "Tools", "Naming", "Tools > Naming\n\nA tool has a name like find_customer."
)
MEMORY = Chunk("memory#0", "memory", "Memory", "Intro", "Memory > Intro\n\nmemory lasts.")
ERRORS = Chunk("tools#1", "tools", "Tools", "Errors", "Tools > Errors\n\nA tool error says why.")


def make_index(*chunks: Chunk) -> VectorIndex:
    index = VectorIndex(fake_embed)
    index.add(list(chunks))
    return index


def search(index: VectorIndex, query: str) -> Any:
    return search_corpus_tool(index).fn(query=query)


# --- 1. search_corpus_tool ------------------------------------------------------------------


def test_the_tool_is_a_read_only_search_corpus() -> None:
    tool = search_corpus_tool(make_index(CACHING))
    assert tool.name == "search_corpus"
    assert tool.description == SEARCH_DESCRIPTION
    assert tool.input_schema == SEARCH_SCHEMA
    assert tool.read_only, "searching changes nothing: read_only=True"


def test_results_are_search_result_blocks() -> None:
    results = search(make_index(CACHING, NAMING, MEMORY), "find_customer")
    assert isinstance(results, list), "return to_search_results(...) of the chosen chunks"
    assert results[0] == to_search_results([NAMING])[0]  # type: ignore[index]


def test_a_keyword_match_comes_first() -> None:
    # No vector knows "find_customer" (all score 0); BM25 finds it, so the fusion lifts it.
    results = search(make_index(CACHING, MEMORY, ERRORS, NAMING), "find_customer")
    assert [b["source"] for b in results] == ["tools#0", "caching#0", "memory#0"], (
        "fuse the BM25 ranking and the vector ranking"
    )


def test_a_meaning_match_comes_first() -> None:
    # "cached" isn't a word in any chunk (BM25 finds nothing), but its vector matches caching#0.
    results = search(make_index(MEMORY, NAMING, CACHING), "cached prompts")
    assert results[0]["source"] == "caching#0", "include the vector ranking in the fusion"


def test_at_most_search_k_passages() -> None:
    results = search(make_index(CACHING, NAMING, MEMORY, ERRORS), "tool")
    assert len(results) == 3, "keep the top SEARCH_K (3) after fusing"


def test_each_search_ranks_wide_before_fusing(monkeypatch: pytest.MonkeyPatch) -> None:
    seen: list[list[list[str]]] = []
    real = library.fuse
    monkeypatch.setattr(library, "fuse", lambda rankings: seen.append(rankings) or real(rankings))
    search(make_index(CACHING, NAMING, MEMORY, ERRORS), "tool")
    assert len(seen) == 1 and len(seen[0]) == 2, "one fuse call with two rankings: BM25, vector"
    assert len(seen[0][1]) == 4, "the vector ranking has WIDE (20) candidates, here all 4 chunks"


def test_an_empty_index_returns_not_found() -> None:
    assert search(make_index(), "anything") == NOT_FOUND


# --- 2. the citation swap -------------------------------------------------------------------


def make(r: Replay, root: Path) -> ResearchAssistant:
    tools = [search_corpus_tool(make_index(CACHING, NAMING, MEMORY))]
    return ResearchAssistant(r.client, model="claude-haiku-5-5", tools=tools, memory_root=root)


def test_the_system_prompt_has_the_grounded_rule(replay: ReplayFactory, tmp_path: Path) -> None:
    r = replay("not_covered")
    make(r, tmp_path).ask("Hi")
    check_text(
        r.requests[0]["system"][0]["text"],
        SYSTEM_PROMPT + "\n\n" + GROUNDED_RULE + "\n\n" + MEMORY_RULE,
    )


def test_the_tool_result_carries_search_result_blocks(
    replay: ReplayFactory, tmp_path: Path
) -> None:
    r = replay("search_call", "cited")
    make(r, tmp_path).ask("How should I name tools?")
    [result] = r.requests[1]["messages"][-1]["content"]
    assert isinstance(result["content"], list), "the blocks reach the model, not their str()"
    assert result["content"][0]["source"] == "tools#0"


def test_the_reply_has_numbered_sources_and_is_grounded(
    replay: ReplayFactory, tmp_path: Path
) -> None:
    r = replay("search_call", "cited")
    reply = make(r, tmp_path).ask("How should I name tools?")
    check_text(reply.text, "Name a tool after what it does, like find_customer [1].")
    assert reply.sources == ["[1] tools#0: A tool has a name like find_customer."]
    assert reply.grounded is True


def test_an_answer_without_citations_is_not_grounded(replay: ReplayFactory, tmp_path: Path) -> None:
    r = replay("search_call", "not_covered")
    reply = make(r, tmp_path).ask("What is the capital of Australia?")
    check_text(reply.text, "The library doesn't cover that.")
    assert reply.sources == []
    assert reply.grounded is False


def test_reply_drops_unverified_and_adds_grounded() -> None:
    names = [f.name for f in fields(Reply)]
    assert "unverified" not in names, "API citations replace v2's check: remove unverified"
    assert names.index("grounded") == names.index("sources") + 1, "grounded comes after sources"


def test_a_failed_question_still_leaves_no_trace(replay: ReplayFactory, tmp_path: Path) -> None:
    r = replay("search_call", "overloaded")
    assistant = make(r, tmp_path)
    with pytest.raises(anthropic.APIStatusError):
        assistant.ask("How should I name tools?")
    assert assistant.messages == [], "v4's rollback stays"
