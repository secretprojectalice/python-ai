from collections.abc import Callable
from typing import Any

import pytest
from conftest import FakeCounter
from context import ContextFullError, ContextReport, context_report, count_tokens, ensure_room
from textcheck import check_text

Counter = Callable[[], FakeCounter]
MODEL = "claude-haiku-5-5"
SYSTEM = "You are a research assistant. Be brief."  # 39 characters: 9 tokens in the fake
TOOLS: list[dict[str, Any]] = [
    {"name": "search", "description": "Search.", "input_schema": {"type": "object"}},
    {"name": "read_document", "description": "Read.", "input_schema": {"type": "object"}},
]
MESSAGES: list[dict[str, Any]] = [
    {"role": "user", "content": "What is prompt caching?"},
    {"role": "assistant", "content": "It reuses the start of a prompt."},
    {"role": "user", "content": "What breaks it?"},
]

# The fake API counts 1 token per 4 characters of system prompt, 200 per tool,
# 10 per message, plus 3 for every request (see conftest.py).


# --- count_tokens ---------------------------------------------------------------------------


def test_count_tokens_sends_every_part(counter: Counter) -> None:
    c = counter()
    assert count_tokens(c.client, MODEL, MESSAGES, system=SYSTEM, tools=TOOLS) == 3 + 9 + 400 + 30
    sent = c.requests[0]
    assert sent["model"] == MODEL
    assert (sent["system"], sent["tools"], sent["messages"]) == (SYSTEM, TOOLS, MESSAGES)


def test_count_tokens_leaves_out_missing_parts(counter: Counter) -> None:
    c = counter()
    assert count_tokens(c.client, MODEL, MESSAGES) == 3 + 30
    sent = c.requests[0]
    assert "system" not in sent, "no system prompt: pass anthropic.omit"
    assert "tools" not in sent, "no tools: pass anthropic.omit"


# --- context_report -------------------------------------------------------------------------


def test_report_splits_the_request_into_parts(counter: Counter) -> None:
    c = counter()
    report = context_report(c.client, MODEL, MESSAGES, system=SYSTEM, tools=TOOLS)
    assert report == ContextReport(system=9, tools=400, messages=33), (
        "messages get the rest: total - system - tools (3 base + 3 x 10)"
    )
    assert report.total == 442


def test_report_without_system_or_tools(counter: Counter) -> None:
    c = counter()
    report = context_report(c.client, MODEL, MESSAGES)
    assert report == ContextReport(system=0, tools=0, messages=33)


def test_report_counts_with_the_given_model(counter: Counter) -> None:
    c = counter()
    context_report(c.client, "claude-sonnet-5-5", MESSAGES, system=SYSTEM, tools=TOOLS)
    assert c.requests, "count with client.messages.count_tokens"
    assert {r["model"] for r in c.requests} == {"claude-sonnet-5-5"}, "token counts are per model"


# --- ensure_room ----------------------------------------------------------------------------


def test_a_request_that_fits_exactly_passes() -> None:
    ensure_room(ContextReport(system=100, tools=400, messages=500), window=2000, reserve=1000)


def test_a_request_without_room_for_the_answer_fails() -> None:
    with pytest.raises(ContextFullError) as e:
        ensure_room(ContextReport(system=100, tools=400, messages=501), window=2000, reserve=1000)
    check_text(
        str(e.value), "Context full: 1001 tokens + 1000 reserved for the answer > 2000 window."
    )
