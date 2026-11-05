---
id: m0-generators
title: Generators and streaming
minutes: 15
---
# Generators and streaming

> **Why this matters for agents:** generators produce values one at a time, as they become available. You'll meet them in LangGraph's `.stream()`, in data pipelines, and in streamed model responses. Most agent loops simply wait for the full response, because they need all of it before acting. Streaming matters when a person is watching (chat UIs, live progress) and for long outputs, where it keeps the connection alive. This platform's live Run output is a generator too.

## `yield`: a function that produces values lazily

A function containing `yield` is a **generator function**. Calling it runs nothing; it returns a generator. Each `next()` runs the body until the next `yield`, hands out that value, and pauses there:

```python
def count_up(limit: int):
    print("start")
    for i in range(limit):
        yield i
    print("end")

numbers = count_up(3)   # nothing printed yet
print(next(numbers))    # prints "start", then 0
print(next(numbers))    # 1
for n in numbers:       # 2, then "end"; the loop stops on StopIteration
    print(n)
```

Values are produced **on demand**, one at a time. A generator can read a 10 GB file line by line, or an endless stream, without holding it all in memory.

## Generators are single-use

A generator remembers where it stopped. Once it's exhausted, it stays exhausted:

```python
squares = (n * n for n in range(3))   # a generator expression
print(list(squares))   # [0, 1, 4]
print(list(squares))   # []: already consumed
```

If you need the values twice, store them in a list, or call the generator function again.

## Pipelines and `yield from`

Generators chain into **pipelines**: each stage consumes the previous one lazily. Only one item flows through at a time:

```python
def read_lines(path: str):
    with open(path) as f:
        for line in f:
            yield line.rstrip("\n")

def non_empty(lines):
    for line in lines:
        if line:
            yield line

for line in non_empty(read_lines("log.txt")):
    print(line)
```

`yield from other` yields every item of `other`. It's a shortcut for `for x in other: yield x`.

## Async generators

Network streams arrive asynchronously. An `async def` with `yield` is an **async generator**, and you consume it with `async for`:

```python
import asyncio

async def ticks(n: int):
    for i in range(n):
        await asyncio.sleep(0.1)   # e.g. waiting for the next network chunk
        yield i

async def main() -> None:
    async for t in ticks(3):
        print(t)

asyncio.run(main())
```

Same idea, same pipelines; just `async for` instead of `for`.

## What a streamed LLM response looks like

With `stream: true`, the Messages API answers with **Server-Sent Events** (SSE): text lines in the form `event: <name>` and `data: <json>`, with a blank line after each event:

```text
event: message_start
data: {"type":"message_start","message":{"id":"msg_1","role":"assistant","content":[]}}

event: content_block_delta
data: {"type":"content_block_delta","index":0,"delta":{"type":"text_delta","text":"Hel"}}

event: content_block_delta
data: {"type":"content_block_delta","index":0,"delta":{"type":"text_delta","text":"lo!"}}

event: message_stop
data: {"type":"message_stop"}
```

The text arrives in pieces (`"Hel"`, `"lo!"`) inside `content_block_delta` events. Other events carry metadata: `message_start`, `content_block_start` / `content_block_stop`, `message_delta` (stop reason and token usage), `ping` (keep-alive), and `error`.

The SDK parses this for you, and hands you a generator of text:

```python
with client.messages.stream(model="claude-haiku-5-5", max_tokens=500, messages=messages) as stream:
    for text in stream.text_stream:
        print(text, end="", flush=True)   # flush: show it now, don't buffer
    message = stream.get_final_message()  # the complete response, same as without streaming
```

`get_final_message()` is also the common way to handle **long outputs** when nobody is watching: you stream, so the connection stays alive, but then work with the complete message as usual. The SDK refuses non-streaming requests it expects to run longer than about 10 minutes.

You'll use that in Module 1. In this lesson's exercise, you'll build the parsing yourself, which is the best way to understand what the SDK does.

## Key points

- `yield` makes a generator: lazy, one value at a time, paused between values.
- A generator is single-use; once exhausted, it yields nothing.
- Chain generators into pipelines; `yield from` delegates to another iterable.
- `async def` + `yield` is an async generator; consume it with `async for`.
- A streamed LLM response is a sequence of SSE events; the text comes in `content_block_delta` events.
