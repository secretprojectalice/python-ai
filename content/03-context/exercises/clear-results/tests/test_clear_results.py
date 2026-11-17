import os
from collections.abc import Callable
from pathlib import Path
from typing import Any

from agent import clear_old_results, run_agent
from conftest import Replay
from research import research_tools
from sources import CorpusSource
from textcheck import check_text

ReplayFactory = Callable[..., Replay]
TOOLS = research_tools(CorpusSource(Path(os.environ.get("CORPUS_DIR", "/corpus"))))
SESSION = ["search", "read-caching", "read-large", "read-windows", "read-memory", "answer"]


def call(tool_id: str, name: str) -> dict[str, Any]:
    return {"type": "tool_use", "id": tool_id, "name": name, "input": {}}


def result(tool_id: str, content: str) -> dict[str, Any]:
    return {"type": "tool_result", "tool_use_id": tool_id, "content": content, "is_error": False}


def conversation() -> list[dict[str, Any]]:
    """A question, a search, two reads, with a note before each call."""
    return [
        {"role": "user", "content": "What breaks the cache?"},
        {"role": "assistant", "content": [call("t1", "search")]},
        {"role": "user", "content": [result("t1", "1. [prompt-caching] Prompt caching")]},
        {
            "role": "assistant",
            "content": [{"type": "text", "text": "Reading it."}, call("t2", "read_document")],
        },
        {"role": "user", "content": [result("t2", "# Prompt caching (page 1 of 3)")]},
        {"role": "assistant", "content": [call("t3", "read_document")]},
        {"role": "user", "content": [result("t3", "# Prompt caching (page 2 of 3)")]},
    ]


def contents(messages: list[dict[str, Any]]) -> list[str]:
    """Every tool result's content, in order."""
    return [
        block["content"]
        for message in messages
        if isinstance(message["content"], list)
        for block in message["content"]
        if block["type"] == "tool_result"
    ]


# --- clear_old_results ----------------------------------------------------------------------


def test_older_results_get_the_placeholder_with_their_tools_name() -> None:
    cleared = contents(clear_old_results(conversation(), keep_last=1))
    check_text(cleared[0], "[cleared: call search again if you need this]")
    check_text(cleared[1], "[cleared: call read_document again if you need this]")


def test_the_newest_keep_last_results_stay_in_full() -> None:
    assert contents(clear_old_results(conversation(), keep_last=2))[1:] == [
        "# Prompt caching (page 1 of 3)",
        "# Prompt caching (page 2 of 3)",
    ], "keep the newest keep_last results unchanged"


def test_the_rest_of_the_conversation_is_unchanged() -> None:
    messages = conversation()
    cleared = clear_old_results(messages, keep_last=0)
    assert len(cleared) == len(messages), "keep every message: replace content, don't delete"
    for before, after in zip(messages, cleared, strict=True):
        assert after["role"] == before["role"]
        if before["role"] == "assistant" or isinstance(before["content"], str):
            assert after == before, "only tool_result blocks change"
    block = cleared[2]["content"][0]
    assert {k: v for k, v in block.items() if k != "content"} == {
        "type": "tool_result",
        "tool_use_id": "t1",
        "is_error": False,
    }, "keep the block's other keys (tool_use_id, is_error) as they are"


def test_results_in_one_message_count_one_by_one() -> None:
    messages = [
        {"role": "user", "content": "Compare two articles."},
        {
            "role": "assistant",
            "content": [call("t1", "read_document"), call("t2", "read_document")],
        },
        {"role": "user", "content": [result("t1", "# Cost control"), result("t2", "# Caching")]},
    ]
    assert contents(clear_old_results(messages, keep_last=1)) == [
        "[cleared: call read_document again if you need this]",
        "# Caching",
    ], "two results in one message are two results: keep only the newer one"


def test_nothing_is_cleared_when_there_are_few_results() -> None:
    assert clear_old_results(conversation(), keep_last=5) == conversation(), (
        "with fewer results than keep_last, nothing is cleared"
    )


# --- run_agent ------------------------------------------------------------------------------


def test_nothing_is_cleared_below_the_threshold(replay: ReplayFactory) -> None:
    # The fixtures' contexts: 900, 1300, 1700, 2100, 1700, 1950 tokens; CLEAR_AT is 2000.
    r = replay(*SESSION)
    run_agent(r.client, "claude-haiku-5-5", "How do agents keep their context small?", TOOLS)
    for i, request in enumerate(r.requests[:4], 1):
        assert not any(c.startswith("[cleared: ") for c in contents(request["messages"])), (
            f"call {i}: nothing should be cleared while the context is under CLEAR_AT"
        )


def test_the_results_are_cleared_after_the_threshold(replay: ReplayFactory) -> None:
    r = replay(*SESSION)
    run_agent(r.client, "claude-haiku-5-5", "How do agents keep their context small?", TOOLS)
    sent = contents(r.requests[4]["messages"])  # call 5, after call 4 went over CLEAR_AT
    assert sent[:2] == [
        "[cleared: call search again if you need this]",
        "[cleared: call read_document again if you need this]",
    ], "call 5: call 4's context was over CLEAR_AT, so all but the newest KEEP_LAST are cleared"
    assert sent[2].startswith("# Large tool results"), "call 5: the newest two stay in full"
    assert sent[3].startswith("# Context windows"), "call 5: the newest two stay in full"


def test_the_cleared_history_is_kept_for_later_calls(replay: ReplayFactory) -> None:
    r = replay(*SESSION)
    task = "How do agents keep their context small?"
    result = run_agent(r.client, "claude-haiku-5-5", task, TOOLS)
    before, after = r.requests[4]["messages"], r.requests[5]["messages"]
    assert after[: len(before)] == before, (
        "call 6 must start with exactly what call 5 sent (so the cache still matches): "
        "keep sending the cleared messages"
    )
    assert [c.cleared for c in result.calls] == [0, 0, 0, 0, 2, 2]
    assert "[prompt-caching]" in result.text
