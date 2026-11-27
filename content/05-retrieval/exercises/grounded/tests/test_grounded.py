import json
from collections.abc import Callable

from anthropic.types import Message
from chunks import Chunk
from conftest import FIXTURES, Replay
from grounded import NOT_FOUND, ask, cited_answer, to_search_results
from textcheck import check_text

ReplayFactory = Callable[..., Replay]

CACHING = Chunk(
    "caching#1",
    "caching",
    "Prompt caching",
    "How it works",
    "Prompt caching > How it works\n\nMark a point as cacheable.\n\nReads cost a tenth.",
)
TOOLS = Chunk("tools#0", "tools", "Tools", "Introduction", "Tools > Introduction\n\nA tool acts.")


def response(name: str) -> Message:
    return Message.model_validate(json.loads((FIXTURES / f"{name}.json").read_text()))


# --- to_search_results ----------------------------------------------------------------------


def test_one_search_result_block_per_chunk_in_order() -> None:
    blocks = to_search_results([TOOLS, CACHING])
    assert isinstance(blocks, list), "with chunks, return a list of blocks"
    assert [b["source"] for b in blocks] == ["tools#0", "caching#1"], "source is the chunk id"
    types = [b["type"] for b in blocks]
    assert types == ["search_result", "search_result"], f"type must be 'search_result': {types}"


def test_the_title_is_title_then_heading() -> None:
    [block] = to_search_results([CACHING])
    check_text(block["title"], "Prompt caching > How it works")


def test_each_paragraph_is_its_own_text_block() -> None:
    [block] = to_search_results([CACHING])
    assert block["content"] == [
        {"type": "text", "text": "Mark a point as cacheable."},
        {"type": "text", "text": "Reads cost a tenth."},
    ], "one text block per paragraph, without the 'title > heading' line (use paragraphs)"


def test_citations_are_enabled_on_every_block() -> None:
    blocks = to_search_results([TOOLS, CACHING])
    assert all(b.get("citations") == {"enabled": True} for b in blocks), (
        "citations are off by default: set 'citations': {'enabled': True} on each block"
    )


def test_no_chunks_returns_the_not_found_text() -> None:
    assert to_search_results([]) == NOT_FOUND


# --- cited_answer ---------------------------------------------------------------------------


def test_each_cited_part_gets_its_number_after_it() -> None:
    answer = cited_answer(response("cited"))
    check_text(
        answer.text,
        "The API reuses an unchanged prefix [1], and a timestamp at the start breaks it [2].",
    )


def test_sources_are_numbered_with_their_cited_text() -> None:
    answer = cited_answer(response("cited"))
    check_text(
        "\n".join(answer.sources),
        "[1] caching#1: The API reuses an unchanged prefix.\n"
        "[2] caching#2: A timestamp changes every call.",
    )


def test_the_same_passage_cited_again_reuses_its_number() -> None:
    answer = cited_answer(response("same_twice"))
    check_text(answer.text, "Mark a point as cacheable [1]; reads after it are cheaper [1] [2].")


def test_another_passage_from_the_same_source_gets_a_new_number() -> None:
    answer = cited_answer(response("same_twice"))
    check_text(
        "\n".join(answer.sources),
        "[1] caching#1: Mark a point as cacheable.\n[2] caching#1: Reads cost a tenth.",
    )


def test_an_answer_with_citations_is_grounded() -> None:
    assert cited_answer(response("cited")).grounded is True


def test_an_answer_without_citations_is_not_grounded() -> None:
    answer = cited_answer(response("not_covered"))
    check_text(answer.text, "The documents don't cover the capital of Australia.")
    assert answer.sources == []
    assert answer.grounded is False, "no citations: grounded is False"


# --- in the loop ----------------------------------------------------------------------------


def test_the_tool_result_carries_your_search_result_blocks(replay: ReplayFactory) -> None:
    fake = replay("search_call", "cited")
    final = ask(fake.client, "claude-haiku-5-5", "What is caching?", lambda q: [CACHING])
    [tool_result] = fake.requests[1]["messages"][-1]["content"]
    assert tool_result["content"] == to_search_results([CACHING])
    assert cited_answer(final).grounded


def test_an_empty_search_sends_the_not_found_text(replay: ReplayFactory) -> None:
    fake = replay("search_call", "not_covered")
    ask(fake.client, "claude-haiku-5-5", "What is the capital of Australia?", lambda q: [])
    [tool_result] = fake.requests[1]["messages"][-1]["content"]
    assert tool_result["content"] == NOT_FOUND
