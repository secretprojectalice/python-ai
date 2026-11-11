import asyncio
import time
from typing import Any

import pytest
from anthropic.types import ToolUseBlock
from scheduler import plan_batches, run_turn
from toolkit import Tool, ToolError

EVENTS: list[str] = []  # "start t1", "end t1", "cancelled t1", in the order they happened


def block(id: str, name: str, **args: Any) -> ToolUseBlock:
    return ToolUseBlock(type="tool_use", id=id, name=name, input={"id": id, **args})


def make_tool(name: str, *, read_only: bool, timeout: float = 5.0) -> Tool:
    async def fn(id: str, delay: float = 0.05, fail: bool = False) -> str:
        EVENTS.append(f"start {id}")
        try:
            await asyncio.sleep(delay)
        except asyncio.CancelledError:
            EVENTS.append(f"cancelled {id}")
            raise
        if fail:
            raise ToolError(f"{name} failed on purpose")
        EVENTS.append(f"end {id}")
        return f"{name} {id} done"

    return Tool(name, f"The {name} tool.", {"type": "object"}, fn, read_only, timeout)


TOOLS = {
    "search": make_tool("search", read_only=True),
    "read": make_tool("read", read_only=True, timeout=0.2),
    "save": make_tool("save", read_only=False, timeout=0.1),
    "delete": make_tool("delete", read_only=False),
}


@pytest.fixture(autouse=True)
def _reset_events() -> None:
    EVENTS.clear()


def ids(batches: list[list[Any]]) -> list[list[str]]:
    return [[b.id for b in batch] for batch in batches]


def run(blocks: list[ToolUseBlock]) -> tuple[list[dict[str, Any]], float]:
    start = time.perf_counter()
    results = asyncio.run(run_turn(blocks, TOOLS))
    return results, time.perf_counter() - start


# --- plan_batches ---------------------------------------------------------------------------


def test_reads_are_grouped_and_a_write_is_alone() -> None:
    blocks = [
        block("t1", "search"),
        block("t2", "search"),
        block("t3", "save"),
        block("t4", "search"),
        block("t5", "read"),
    ]
    assert ids(plan_batches(blocks, TOOLS)) == [["t1", "t2"], ["t3"], ["t4", "t5"]]


def test_consecutive_writes_each_get_their_own_batch() -> None:
    blocks = [block("t1", "save"), block("t2", "delete"), block("t3", "save")]
    assert ids(plan_batches(blocks, TOOLS)) == [["t1"], ["t2"], ["t3"]]


def test_only_reads_make_one_batch() -> None:
    blocks = [block("t1", "search"), block("t2", "read"), block("t3", "search")]
    assert ids(plan_batches(blocks, TOOLS)) == [["t1", "t2", "t3"]]


def test_a_turn_starting_and_ending_with_writes() -> None:
    blocks = [block("t1", "save"), block("t2", "search"), block("t3", "delete")]
    assert ids(plan_batches(blocks, TOOLS)) == [["t1"], ["t2"], ["t3"]]


def test_an_unknown_tool_counts_as_read_only() -> None:
    blocks = [block("t1", "search"), block("t2", "nope"), block("t3", "search")]
    assert ids(plan_batches(blocks, TOOLS)) == [["t1", "t2", "t3"]]


def test_no_blocks_no_batches() -> None:
    assert plan_batches([], TOOLS) == []


# --- run_turn: results ----------------------------------------------------------------------


def test_one_result_per_block_in_block_order() -> None:
    blocks = [
        block("t1", "search", delay=0.2),
        block("t2", "search", delay=0.01),
        block("t3", "save"),
        block("t4", "nope"),
    ]
    results, _ = run(blocks)
    assert results == [
        {"type": "tool_result", "tool_use_id": "t1", "content": "search t1 done"},
        {"type": "tool_result", "tool_use_id": "t2", "content": "search t2 done"},
        {"type": "tool_result", "tool_use_id": "t3", "content": "save t3 done"},
        {
            "type": "tool_result",
            "tool_use_id": "t4",
            "content": "Error: unknown tool 'nope'",
            "is_error": True,
        },
    ]


def test_a_failing_tool_does_not_stop_the_others() -> None:
    results, _ = run([block("t1", "search", fail=True), block("t2", "search")])
    assert results[0]["is_error"] is True
    assert results[0]["content"] == "search failed on purpose"
    assert results[1]["content"] == "search t2 done"


# --- run_turn: scheduling -------------------------------------------------------------------


def test_reads_in_a_batch_run_concurrently() -> None:
    blocks = [block("t1", "search", delay=0.3), block("t2", "search", delay=0.3)]
    _, elapsed = run(blocks)
    assert EVENTS[:2] == ["start t1", "start t2"], f"both reads should start first: {EVENTS}"
    assert elapsed < 0.5, f"took {elapsed:.2f}s: two 0.3s reads should overlap"


def test_a_write_waits_for_earlier_calls_and_later_calls_wait_for_it() -> None:
    blocks = [
        block("t1", "search", delay=0.2),
        block("t2", "save", delay=0.1),
        block("t3", "search", delay=0.01),
    ]
    run(blocks)
    assert EVENTS == ["start t1", "end t1", "start t2", "end t2", "start t3", "end t3"]


def test_writes_run_one_at_a_time_in_order() -> None:
    blocks = [block("t1", "save", delay=0.1), block("t2", "delete", delay=0.01)]
    run(blocks)
    assert EVENTS == ["start t1", "end t1", "start t2", "end t2"]


# --- run_turn: timeouts ---------------------------------------------------------------------


def test_a_slow_read_times_out_with_this_message() -> None:
    # "read" has timeout=0.2
    results, elapsed = run([block("t1", "read", delay=2), block("t2", "search")])
    assert results[0] == {
        "type": "tool_result",
        "tool_use_id": "t1",
        "content": "Error: read timed out after 0.2s. "
        "Try again later or continue without this result.",
        "is_error": True,
    }
    assert results[1]["content"] == "search t2 done", "the other read in the batch still works"
    assert elapsed < 1, f"took {elapsed:.2f}s: the slow read should stop at its 0.2s timeout"


def test_a_timed_out_read_is_cancelled() -> None:
    run([block("t1", "read", delay=2)])
    assert "cancelled t1" in EVENTS, "the slow call must be cancelled, not left running"


def test_a_slow_write_is_never_timed_out() -> None:
    # "save" has timeout=0.1, but a write must run to the end
    results, _ = run([block("t1", "save", delay=0.3)])
    assert results == [{"type": "tool_result", "tool_use_id": "t1", "content": "save t1 done"}]
