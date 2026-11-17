import os
from collections.abc import Callable
from pathlib import Path
from typing import Any

from agent import SUMMARY_PROMPT, SYSTEM_PROMPT, compact, find_cut, run_agent
from conftest import Replay
from research import research_tools
from sources import CorpusSource
from textcheck import check_text

ReplayFactory = Callable[..., Replay]
TOOLS = research_tools(CorpusSource(Path(os.environ.get("CORPUS_DIR", "/corpus"))))
SPECS = [tool.spec() for tool in TOOLS]
SYSTEM = [{"type": "text", "text": SYSTEM_PROMPT, "cache_control": {"type": "ephemeral"}}]
TASK = "What breaks the cache?"
SUMMARY = (
    "Searched for ways to keep the context small; four articles found.\n"
    "Read [prompt-caching]: a repeated prefix costs a tenth, but the context doesn't shrink.\n"
    "Open: large tool results, context windows, short-term memory."
)
SESSION = [
    "search",
    "read-caching",
    "read-large",
    "read-windows",
    "summary",
    "read-memory",
    "answer",
]


def turn(tool_id: str, doc_id: str) -> list[dict[str, Any]]:
    """One assistant turn that reads a document, and its result."""
    return [
        {
            "role": "assistant",
            "content": [
                {"type": "text", "text": f"Reading {doc_id}."},
                {"type": "tool_use", "id": tool_id, "name": "read_document", "input": {}},
            ],
        },
        {
            "role": "user",
            "content": [
                {"type": "tool_result", "tool_use_id": tool_id, "content": f"# {doc_id} ..."}
            ],
        },
    ]


def conversation() -> list[dict[str, Any]]:
    """The task, then three turns: messages 1, 3 and 5 are the assistant's."""
    return [
        {"role": "user", "content": TASK},
        *turn("t1", "prompt-caching"),
        *turn("t2", "cost-control"),
        *turn("t3", "context-windows"),
    ]


# --- find_cut -------------------------------------------------------------------------------


def test_the_cut_is_at_the_keep_turns_th_assistant_message_from_the_end() -> None:
    assert find_cut(conversation(), keep_turns=2) == 3, (
        "assistant messages are at 1, 3 and 5: the 2nd from the end is at index 3"
    )
    assert find_cut(conversation(), keep_turns=1) == 5


def test_with_too_few_turns_the_cut_is_right_after_the_task() -> None:
    assert find_cut(conversation(), keep_turns=3) == 1, "3 turns, keep 3: nothing to summarize"
    assert find_cut(conversation(), keep_turns=5) == 1, "3 turns, keep 5: nothing to summarize"


# --- compact --------------------------------------------------------------------------------


def test_the_summary_call_sends_the_head_with_the_instruction_last(
    replay: ReplayFactory,
) -> None:
    r = replay("summary")
    messages = conversation()
    compact(r.client, "claude-haiku-5-5", TASK, SYSTEM, SPECS, messages, keep_turns=2)
    request = r.requests[0]
    assert request["system"] == SYSTEM, "send the same system as the agent's calls"
    assert request["tools"] == SPECS, "send the same tools: the head has tool_use blocks"
    assert request.get("tool_choice") == {"type": "none"}, "the summary call must not use tools"
    sent = request["messages"]
    assert sent[:2] == messages[:2], "send the messages before the cut (indexes 0 to 2)"
    assert len(sent) == 3, "send only the messages before the cut, with no extra message"
    assert sent[2]["content"][:-1] == messages[2]["content"], "keep the last message's blocks"
    assert sent[2]["content"][-1] == {"type": "text", "text": SUMMARY_PROMPT}, (
        "add SUMMARY_PROMPT as a text block at the end of the last message: add_text()"
    )


def test_the_new_history_is_the_summary_then_the_tail(replay: ReplayFactory) -> None:
    r = replay("summary")
    messages = conversation()
    new = compact(r.client, "claude-haiku-5-5", TASK, SYSTEM, SPECS, messages, keep_turns=2)
    assert new[0]["role"] == "user"
    check_text(new[0]["content"], f"{TASK}\n\nSummary of the work so far:\n{SUMMARY}")
    assert new[1:] == conversation()[3:], "after the summary: the messages from the cut on"


def test_with_too_few_turns_nothing_is_compacted(replay: ReplayFactory) -> None:
    r = replay()  # no responses: a model call fails the test
    new = compact(r.client, "claude-haiku-5-5", TASK, SYSTEM, SPECS, conversation(), 3)
    assert new == conversation(), "with nothing before the cut, return the messages as they are"


# --- run_agent ------------------------------------------------------------------------------


def test_the_agent_compacts_above_the_threshold(replay: ReplayFactory) -> None:
    # The fixtures' contexts: 900, 1300, 1700, 2100 (over COMPACT_AT, 2000), then the
    # summary call, then 1500 and 1850.
    r = replay(*SESSION)
    task = "How do agents keep their context small?"
    result = run_agent(r.client, "claude-haiku-5-5", task, TOOLS)
    for i, request in enumerate(r.requests[:4], 1):
        assert "tool_choice" not in request, f"call {i}: no compaction below COMPACT_AT"
    assert r.requests[4].get("tool_choice") == {"type": "none"}, (
        "call 5 should be the summary call: call 4's context was over COMPACT_AT"
    )
    after = r.requests[5]["messages"]
    assert after[0]["content"].startswith(f"{task}\n\nSummary of the work so far:\n"), (
        "call 6: the first message is the task and the summary"
    )
    assert len(after) == 5, "call 6: the summary plus the newest 2 turns (4 messages)"
    assert r.requests[6]["messages"][:5] == after, (
        "call 7 must start with exactly what call 6 sent: keep sending the new history"
    )
    assert [c.messages for c in result.calls] == [1, 3, 5, 7, 5, 7]
    assert "[prompt-caching]" in result.text
