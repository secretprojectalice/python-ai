import os
from collections.abc import Callable
from pathlib import Path
from typing import Any

import anthropic
import pytest
from assistant import SYSTEM_PROMPT, AgentError, BudgetExceededError, ResearchAssistant
from citations import CITATION_RULE
from conftest import Replay
from context import SUMMARY_PROMPT
from research import read_document, research_tools
from sources import CorpusSource
from textcheck import check_text
from tools import Notebook
from trim import make_trim_result

ReplayFactory = Callable[..., Replay]
CORPUS = CorpusSource(Path(os.environ.get("CORPUS_DIR", "/corpus")))
SUMMARY = "Q: what is prompt caching? Read [prompt-caching]: the API reuses an unchanged prefix."
# What each fixture costs on Haiku 5.5, in USD (uncached x 0.10 + written x 0.125
# + read x 0.01 + output x 0.50, per million tokens):
DONE = 0.00015  # 1,000 uncached, 100 out (every v2 fixture)
CACHED = 0.000255  # 50 uncached, 20,000 read, 100 out
SUMMARY_CALL = 0.00016  # 100 uncached, 5,000 read, 200 out
SMALL = {"clear_at": 2000, "keep_last": 1, "compact_at": 4000}  # demo-sized limits


def make(r: Replay, **kwargs: Any) -> ResearchAssistant:
    tools = research_tools(CORPUS) + Notebook().tools()
    return ResearchAssistant(r.client, model="claude-haiku-5-5", tools=tools, **kwargs)


def results(messages: list[dict[str, Any]]) -> list[str]:
    """Every tool result's content, in order."""
    return [
        block["content"]
        for message in messages
        if isinstance(message["content"], list)
        for block in message["content"]
        if block["type"] == "tool_result"
    ]


# --- given: caching and clearing ------------------------------------------------------------


def test_the_system_prompt_is_cached_and_automatic_caching_is_on(replay: ReplayFactory) -> None:
    r = replay("done")
    make(r).ask("Hi")
    assert r.requests[0]["system"] == [
        {
            "type": "text",
            "text": SYSTEM_PROMPT + "\n\n" + CITATION_RULE,
            "cache_control": {"type": "ephemeral"},
        }
    ], (
        "system must be one cached text block whose text is SYSTEM_PROMPT, a blank line and "
        "CITATION_RULE (v2's citation rule must stay)"
    )
    assert r.requests[0].get("cache_control") == {"type": "ephemeral"}


def test_old_results_are_cleared_above_clear_at(replay: ReplayFactory) -> None:
    # Question 2's read has a context of 3,000 tokens, over clear_at (2,000).
    r = replay("read_caching", "done", "read_cost", "done")
    assistant = make(r, **SMALL)
    assistant.ask("Read the caching article.")
    assistant.ask("Now the cost-control article.")
    sent = results(r.requests[3]["messages"])
    assert sent[0] == "[cleared: call read_document again if you need this]"
    assert sent[1].startswith("# Controlling agent costs"), "the newest keep_last (1) result stays"


# --- 1. a budget that counts cached tokens --------------------------------------------------


def test_cost_counts_cached_tokens(replay: ReplayFactory) -> None:
    r = replay("cached_answer", "done")
    assistant = make(r)
    assistant.ask("Q1")
    assistant.ask("Q2")
    assert assistant.cost_usd == pytest.approx(CACHED + DONE), (
        "count every call with call_cost(model, usage): reads and writes have their own prices"
    )


def test_the_budget_stops_a_session_that_reads_from_the_cache(replay: ReplayFactory) -> None:
    # Two cached answers cost $0.00051 with call_cost, but only $0.00011 counting
    # input_tokens and output_tokens alone.
    r = replay("cached_answer", "cached_answer", "done")
    assistant = make(r, budget_usd=0.0005)
    assistant.ask("Q1")
    assistant.ask("Q2")
    with pytest.raises(BudgetExceededError):
        assistant.ask("Q3")
    assert len(r.requests) == 2, "no model call once the budget is spent, cached tokens included"


def test_each_reply_has_its_questions_cost(replay: ReplayFactory) -> None:
    r = replay("read_caching", "done", "cached_answer")
    assistant = make(r)
    first = assistant.ask("Q1")
    second = assistant.ask("Q2")
    assert first.cost_usd == pytest.approx(2 * DONE), "question 1: two calls"
    assert second.cost_usd == pytest.approx(CACHED), "question 2: one call, mostly cached"


# --- 2. rollback with a snapshot ------------------------------------------------------------


def test_a_failed_question_after_a_clear_restores_the_exact_history(
    replay: ReplayFactory,
) -> None:
    r = replay("read_caching", "done", "read_cost", "overloaded")
    assistant = make(r, **SMALL)
    assistant.ask("Read the caching article.")
    history = [dict(m) for m in assistant.messages]
    with pytest.raises(anthropic.APIStatusError):
        assistant.ask("Now the cost-control article.")
    assert results(r.requests[3]["messages"])[0].startswith("[cleared: "), (
        "the failed question cleared question 1's result before failing"
    )
    assert assistant.messages == history, (
        "a failed question must leave the history exactly as it was, with question 1's "
        "result in full: keep a copy of the list before the question and put it back"
    )
    assert assistant.read_ids == {"prompt-caching"}, "and its reads are rolled back"


def test_a_failed_question_rolls_back_its_messages(replay: ReplayFactory) -> None:
    r = replay("done", "read_caching", "overloaded")
    assistant = make(r)
    assistant.ask("Hi")
    history = list(assistant.messages)
    with pytest.raises(anthropic.APIStatusError):
        assistant.ask("Read the caching article.")
    assert assistant.messages == history


def test_the_turn_limit_still_rolls_back(replay: ReplayFactory) -> None:
    r = replay("read_caching", "read_caching")
    assistant = make(r, max_turns=2)
    with pytest.raises(AgentError):
        assistant.ask("Read it twice.")
    assert assistant.messages == []


# --- 3. compaction between questions --------------------------------------------------------


def test_no_compaction_below_compact_at(replay: ReplayFactory) -> None:
    r = replay("done", "done")
    assistant = make(r, **SMALL)
    assistant.ask("Q1")
    assistant.ask("Q2")
    assert len(r.requests) == 2, "question 1's context (1,000) is under compact_at: no summary"
    assert len(r.requests[1]["messages"]) == 3


def test_compaction_runs_before_the_next_question(replay: ReplayFactory) -> None:
    # Question 1's context is 5,000 tokens, over compact_at (4,000).
    r = replay("long_answer", "summary", "done")
    assistant = make(r, **SMALL)
    assistant.ask("What is prompt caching?")
    reply = assistant.ask("What breaks it?")
    call = r.requests[1]
    assert call.get("tool_choice") == {"type": "none"}, (
        "call 2 should be the summary call: use summarize() before question 2"
    )
    assert call["messages"][-1] == {"role": "user", "content": SUMMARY_PROMPT}
    [first] = r.requests[2]["messages"]
    check_text(first["content"], f"Summary of the session so far:\n{SUMMARY}\n\nWhat breaks it?")
    assert reply.cost_usd == pytest.approx(SUMMARY_CALL + DONE), (
        "the question's cost includes the summary call it triggered"
    )
    assert assistant.cost_usd == pytest.approx(0.00018 + SUMMARY_CALL + DONE)


def test_the_summary_survives_a_failed_question(replay: ReplayFactory) -> None:
    r = replay("long_answer", "summary", "overloaded", "done")
    assistant = make(r, **SMALL)
    assistant.ask("What is prompt caching?")
    with pytest.raises(anthropic.APIStatusError):
        assistant.ask("What breaks it?")
    assert assistant.messages == [], "rolled back to the compacted (empty) history"
    assistant.ask("Does it expire?")
    assert len(r.requests) == 4, "no second summary call: the history is already compacted"
    [first] = r.requests[3]["messages"]
    check_text(first["content"], f"Summary of the session so far:\n{SUMMARY}\n\nDoes it expire?")


# --- v2 still works -------------------------------------------------------------------------


def test_reply_lists_verified_and_unverified_sources(replay: ReplayFactory) -> None:
    r = replay("read_caching", "cite_two")
    reply = make(r).ask("What is prompt caching?")
    assert (reply.sources, reply.unverified) == (["prompt-caching"], ["cost-control"])


def test_history_and_reads_carry_over_between_questions(replay: ReplayFactory) -> None:
    r = replay("read_caching", "done", "cite_caching")
    assistant = make(r)
    assistant.ask("Read the caching article.")
    reply = assistant.ask("What did it say?")
    assert [m["role"] for m in r.requests[2]["messages"]] == [
        "user",
        "assistant",
        "user",
        "assistant",
        "user",
    ]
    assert reply.sources == ["prompt-caching"]


def test_hooks_still_run_on_every_tool_result(replay: ReplayFactory) -> None:
    r = replay("read_caching", "done")
    make(r, after=[make_trim_result(60)]).ask("Read the caching article.")
    full = read_document(CORPUS, "prompt-caching")
    check_text(
        results(r.requests[1]["messages"])[0],
        f"{full[:60]}\n[trimmed: showing 60 of {len(full)} characters]",
    )
