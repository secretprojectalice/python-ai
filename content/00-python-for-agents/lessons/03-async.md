---
id: m0-async
title: async/await
minutes: 15
---
# async/await

> **Why this matters for agents:** agents spend most of their time **waiting**: for the model, for APIs, for tools. When the model asks for three tool calls at once, running them one after another wastes time. `async` code runs them concurrently, puts a timeout on each, and caps how many run at once. The Anthropic SDK (`AsyncAnthropic`), MCP clients and most agent frameworks are async.

## Coroutines and the event loop

`async def` defines a **coroutine function**. Calling it doesn't run the body; it creates a coroutine object. `await` runs it and gives you the result:

```python
import asyncio

async def fetch_weather(city: str) -> str:
    await asyncio.sleep(1)          # stands in for a slow API call
    return f"{city}: sunny"

async def main() -> None:
    print(await fetch_weather("Kyiv"))

asyncio.run(main())   # starts the event loop and runs main() to completion
```

`await` pauses this coroutine **and lets others run** while it waits. That's the whole trick: a single thread juggles many waiting tasks. It's ideal for I/O-bound work like HTTP calls, but it doesn't make CPU-heavy code faster.

## Running things concurrently: `gather`

`asyncio.gather` runs several coroutines at the same time and returns their results **in the order you passed them**, regardless of which finished first:

```python
async def main() -> None:
    results = await asyncio.gather(
        fetch_weather("Kyiv"),
        fetch_weather("Lisbon"),
        fetch_weather("Oslo"),
    )
    print(results)   # ['Kyiv: sunny', 'Lisbon: sunny', 'Oslo: sunny']; takes ~1 s, not 3 s
```

By default, the first exception propagates out of `gather`. With `return_exceptions=True`, exceptions come back as values in the result list instead, so one failing tool doesn't sink the others.

## Timeouts

A tool that hangs must not hang your agent. Put a deadline on it:

```python
async def main() -> None:
    try:
        async with asyncio.timeout(2):          # Python 3.11+
            await fetch_weather("Kyiv")
    except TimeoutError:
        print("weather tool timed out")

# The same, in one call:
#     await asyncio.wait_for(fetch_weather("Kyiv"), timeout=2)
```

When the deadline passes, the awaited coroutine is **cancelled** and `TimeoutError` is raised.

## Limiting concurrency: `Semaphore`

APIs have rate limits. To run 20 calls but at most 3 at a time, use a semaphore as a "3 seats" counter:

```python
limit = asyncio.Semaphore(3)

async def polite_fetch(city: str) -> str:
    async with limit:                  # waits here while 3 others hold a seat
        return await fetch_weather(city)

async def main() -> None:
    cities = [f"city-{i}" for i in range(9)]
    results = await asyncio.gather(*(polite_fetch(c) for c in cities))
    # 9 calls, 3 at a time, 1 s each: ~3 s
```

Create the semaphore **inside** the async code that uses it, so it belongs to the running event loop.

## The pitfall: blocking calls

Inside async code, a normal blocking call freezes **everything**, because it never gives control back to the event loop:

```python
async def bad_tool() -> str:
    time.sleep(2)              # blocks the whole loop: every other task stops too
    return "done"

async def good_tool() -> str:
    await asyncio.sleep(2)     # waits without blocking
    return "done"
```

If you must call blocking code (an old library, file I/O), run it in a thread: `await asyncio.to_thread(blocking_function, arg)`.

## Key points

- `async def` creates coroutines; `await` runs them and lets others run while waiting.
- `asyncio.gather(...)` runs coroutines concurrently and keeps results in **input order**.
- `asyncio.timeout(...)` / `asyncio.wait_for(...)` cancel slow work with `TimeoutError`.
- `asyncio.Semaphore(n)` caps concurrency at `n`.
- Never block inside async code: `await asyncio.sleep`, not `time.sleep`; use `asyncio.to_thread` for blocking calls.
