---
id: m0-parallel-tools
lesson: m0-async
title: Run tool calls in parallel
timeout_s: 30
hints:
  - "Write a helper `async def run_one(call)` that handles a single call (look up, timeout, errors) and returns a string. Then `await asyncio.gather(*(run_one(c) for c in calls))` keeps the order for free."
  - "Inside `run_one`: `async with semaphore:` around `async with asyncio.timeout(timeout_s): result = await tools[call.name](**call.args)`. Create the semaphore inside `run_tool_calls`."
  - "Catch `TimeoutError` before the generic `Exception`: `except TimeoutError: return f\"Error: timed out after {timeout_s}s\"`, then `except Exception as e: return f\"Error: {type(e).__name__}: {e}\"`."
---
The model asked for several tool calls at once. Run them **concurrently**, but safely.

Edit **`agent_tools.py`** and implement `run_tool_calls(calls, tools, timeout_s, max_concurrency)`:

1. Run all calls **concurrently**, with **at most `max_concurrency`** running at the same time.
2. Return one **string** per call, **in the same order** as `calls`. Each tool is an `async` function; turn its return value into a string.
3. Never raise. Instead, return:
   - `"Error: unknown tool '<name>'"` for a name not in `tools`
   - `"Error: timed out after <timeout_s>s"` when a call takes longer than `timeout_s` (the others must still finish normally)
   - `"Error: <ExceptionType>: <message>"` when a tool raises

**Run** fires a batch of realistic calls (fast, slow, broken, unknown) and prints the results and the total time. **Check** runs the hidden tests, which also measure timing.
