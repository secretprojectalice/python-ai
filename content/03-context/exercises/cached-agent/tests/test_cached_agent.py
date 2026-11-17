import os
from collections.abc import Callable
from datetime import datetime
from pathlib import Path

import agent
import pytest
from agent import SYSTEM_PROMPT, call_cost, run_agent
from anthropic.types import Usage
from conftest import Replay
from research import research_tools
from sources import CorpusSource
from textcheck import check_text

ReplayFactory = Callable[..., Replay]
CORPUS = CorpusSource(Path(os.environ.get("CORPUS_DIR", "/corpus")))
TOOLS = research_tools(CORPUS)
CACHED_SYSTEM = [{"type": "text", "text": SYSTEM_PROMPT, "cache_control": {"type": "ephemeral"}}]


def usage(uncached: int, write: int | None, read: int | None, output: int) -> Usage:
    return Usage(
        input_tokens=uncached,
        cache_creation_input_tokens=write,
        cache_read_input_tokens=read,
        output_tokens=output,
    )


# --- call_cost ------------------------------------------------------------------------------


def test_cost_without_any_caching() -> None:
    # 1000 x $0.10 + 200 x $0.50, per million tokens
    assert call_cost("claude-haiku-5-5", usage(1000, None, None, 200)) == pytest.approx(0.0002)


def test_cost_with_cache_writes_and_reads() -> None:
    # 100 x 0.10 + 2000 x 0.10 x 1.25 + 8000 x 0.01 + 300 x 0.50 = 490, per million tokens
    cost = call_cost("claude-haiku-5-5", usage(100, 2000, 8000, 300))
    assert cost == pytest.approx(0.00049), "writes: 1.25 x the input price; reads: PRICES[2]"


def test_cost_uses_the_models_own_prices() -> None:
    # 100 x 2.00 + 2000 x 2.00 x 1.25 + 8000 x 0.20 + 300 x 10.00 = 9800, per million tokens
    assert call_cost("claude-sonnet-5-5", usage(100, 2000, 8000, 300)) == pytest.approx(0.0098)


# --- run_agent ------------------------------------------------------------------------------


def test_the_system_prompt_is_one_cached_block(replay: ReplayFactory) -> None:
    r = replay("search", "read", "answer")
    run_agent(r.client, "claude-haiku-5-5", "What breaks the cache?", TOOLS)
    for i, request in enumerate(r.requests, 1):
        assert request["system"] == CACHED_SYSTEM, (
            f"call {i}: system must be [{{'type': 'text', 'text': SYSTEM_PROMPT, "
            "'cache_control': {'type': 'ephemeral'}}]"
        )


def test_automatic_caching_is_on_for_every_call(replay: ReplayFactory) -> None:
    r = replay("search", "read", "answer")
    run_agent(r.client, "claude-haiku-5-5", "What breaks the cache?", TOOLS)
    for i, request in enumerate(r.requests, 1):
        assert request.get("cache_control") == {"type": "ephemeral"}, (
            f"call {i}: pass cache_control={{'type': 'ephemeral'}} to messages.create"
        )


def test_the_time_goes_into_the_first_message(
    replay: ReplayFactory, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(agent, "clock", lambda: datetime(2026, 11, 13, 9, 30, 15))
    r = replay("search", "read", "answer")
    run_agent(r.client, "claude-haiku-5-5", "What breaks the cache?", TOOLS)
    check_text(
        r.requests[0]["messages"][0]["content"],
        "Current time: 2026-11-13 09:30\n\nWhat breaks the cache?",
    )


def test_the_prefix_stays_the_same_while_the_clock_moves(
    replay: ReplayFactory, monkeypatch: pytest.MonkeyPatch
) -> None:
    times = iter(datetime(2026, 11, 13, 9, minute) for minute in range(30, 40))
    monkeypatch.setattr(agent, "clock", lambda: next(times))
    r = replay("search", "read", "answer")
    run_agent(r.client, "claude-haiku-5-5", "What breaks the cache?", TOOLS)
    first = r.requests[0]
    for i, request in enumerate(r.requests[1:], 2):
        assert request["system"] == first["system"], f"call {i}: the system prompt changed"
        assert request["messages"][0] == first["messages"][0], (
            f"call {i}: the first message changed; read clock() once, before the loop"
        )


def test_the_result_has_each_calls_cost(replay: ReplayFactory) -> None:
    r = replay("search", "read", "answer")
    result = run_agent(r.client, "claude-haiku-5-5", "What breaks the cache?", TOOLS)
    # The fixtures' usage: (uncached, written, read, output) = (40, 1200, 0, 60),
    # (30, 150, 1200, 50) and (20, 400, 1350, 120).
    assert [c.cost_usd for c in result.calls] == pytest.approx([0.000184, 0.00005875, 0.0001255])
    assert result.cost_usd == pytest.approx(0.00036825)
    assert "[prompt-caching]" in result.text
