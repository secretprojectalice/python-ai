import asyncio
import time

from agent_tools import ToolCall, run_tool_calls


def run(calls, tools, timeout_s=2.0, max_concurrency=10):  # type: ignore[no-untyped-def]
    start = time.perf_counter()
    results = asyncio.run(run_tool_calls(calls, tools, timeout_s, max_concurrency))
    return results, time.perf_counter() - start


async def sleepy(name: str, delay: float) -> str:
    await asyncio.sleep(delay)
    return name


def test_calls_run_concurrently() -> None:
    calls = [ToolCall("sleepy", {"name": n, "delay": 0.3}) for n in "abc"]
    results, elapsed = run(calls, {"sleepy": sleepy})
    assert results == ["a", "b", "c"]
    assert elapsed < 0.6, f"took {elapsed:.2f}s: three 0.3s calls should overlap"


def test_results_keep_the_call_order() -> None:
    calls = [
        ToolCall("sleepy", {"name": "slow", "delay": 0.3}),
        ToolCall("sleepy", {"name": "fast", "delay": 0.05}),
    ]
    results, _ = run(calls, {"sleepy": sleepy})
    assert results == ["slow", "fast"]


def test_results_are_strings() -> None:
    async def answer() -> int:
        return 42

    results, _ = run([ToolCall("answer")], {"answer": answer})
    assert results == ["42"]


def test_timeout_only_affects_the_slow_call() -> None:
    calls = [
        ToolCall("sleepy", {"name": "hangs", "delay": 3}),
        ToolCall("sleepy", {"name": "ok", "delay": 0.05}),
    ]
    results, elapsed = run(calls, {"sleepy": sleepy}, timeout_s=0.3)
    assert results == ["Error: timed out after 0.3s", "ok"]
    assert elapsed < 1.0, f"took {elapsed:.2f}s: the timeout should stop the slow call"


def test_errors_become_strings() -> None:
    async def broken() -> str:
        raise ConnectionError("upstream returned 503")

    results, _ = run([ToolCall("broken"), ToolCall("missing")], {"broken": broken})
    assert results == [
        "Error: ConnectionError: upstream returned 503",
        "Error: unknown tool 'missing'",
    ]


def test_concurrency_is_limited() -> None:
    running = 0
    peak = 0

    async def tracked() -> str:
        nonlocal running, peak
        running += 1
        peak = max(peak, running)
        await asyncio.sleep(0.2)
        running -= 1
        return "done"

    results, elapsed = run([ToolCall("tracked") for _ in range(4)], {"tracked": tracked}, max_concurrency=2)
    assert results == ["done"] * 4
    assert peak == 2, f"{peak} calls ran at once; the limit is 2"
    assert 0.35 < elapsed < 0.8, f"took {elapsed:.2f}s: 4 calls of 0.2s, 2 at a time, should take ~0.4s"
