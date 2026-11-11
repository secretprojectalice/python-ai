---
id: m2-parallel-tools
title: Parallel tool calls in an agent
minutes: 15
---
# Parallel tool calls in an agent

> **Why this matters for agents:** in lesson 0.3 you ran a batch of calls concurrently, with timeouts, in order. That's the *how*. In a real agent the harder question is *which* calls may run together. Two searches can overlap safely. A `save_note` and a `list_notes` can't: run them together and the list may miss the note. Get this wrong and the agent is either slow (everything one by one) or subtly broken (writes racing reads).

## The model asks for several calls at once

Claude can return several `tool_use` blocks in one response, and it does when the calls are independent: search two topics, read three papers. You answer them all in the next `user` message (lesson 1.4). Two settings control it:

- **Encourage it** in the system prompt: "When several tool calls don't depend on each other, make them in the same response." Fewer turns means fewer model calls and less waiting.
- **Turn it off** with `tool_choice`: `{"type": "auto", "disable_parallel_tool_use": true}` means at most one tool call per response. Use it when the calls of a turn must not run together and you don't want to schedule them yourself, or while debugging a loop.

```python
response = await client.messages.create(
    model=model, max_tokens=2000, tools=specs, messages=messages,
    tool_choice={"type": "auto", "disable_parallel_tool_use": True},
)
```

## Reads together, writes alone

The model lists the calls in the order it means them. Your job is to run them as fast as possible **without changing what that order means**:

- **Read-only** calls (search, get, list) don't affect each other. Consecutive reads can run concurrently.
- A **write** (save, update, send, delete) changes state that other calls may see. Run it alone: after every call before it has finished, and before any call after it starts.

```
model's order:  search R, search R, save_note W, list_notes R
runs as:        [search, search]  ->  [save_note]  ->  [list_notes]
```

`list_notes` waits for `save_note`, so it sees the new note, just as the model expected. Coding agents work the same way: reading and searching files run in parallel, edits run one at a time.

Mark each tool with a flag, and make the **safe default "write"**:

```python
@dataclass
class Tool:
    ...
    read_only: bool = False   # forgot to set it? the tool runs alone: slower, never wrong
```

A tool wrongly marked as a write only costs time. A write wrongly marked as read-only can race other calls and corrupt results, and that bug appears only sometimes.

Some calls depend on each other's **results**: you can't read a paper before a search returns its id. The model handles those across turns, because it can't write the second call before it sees the first result. Within one turn, the calls it sends are ones it thinks are independent; your scheduler only protects the order of side effects.

## Timeouts: reads yes, writes no

A slow read is safe to stop: nothing changed, and the model gets an error it can work around. Give each tool its **own** timeout, because a search, a page fetch and a database lookup have very different normal speeds. Make the error say what to do next:

```
Error: get_paper timed out after 2.0s. Try again later or continue without this result.
```

A write is different. Cancelling it halfway can leave a change **half made**: a file partly written, a payment sent but not recorded. So don't put a timeout on a write. If writes can hang, fix that inside the tool (the client library's own request timeout, then a check whether the change happened) rather than cancelling it from outside.

## An async agent loop

Concurrent tools need an async loop, and the SDK has an async client with the same API:

```python
from anthropic import AsyncAnthropic

client = AsyncAnthropic()
response = await client.messages.create(model=model, max_tokens=2000, tools=specs, messages=messages)
...
results = await run_turn(blocks, tools)       # tool calls run on the same event loop
```

One event loop can then also serve many agent sessions at once, for example in a web server, because each session spends most of its time waiting.

## Work that takes minutes: jobs

A timeout fits work that should take seconds. For work that takes minutes (a long report, a big crawl), don't make the turn wait. Split it into two tools:

```
start_report(topic) -> "Started job r42. It takes about 5 minutes; check it with check_job."
check_job(job_id)   -> "r42: 60% done" ... later ... "r42: done. <result>"
```

The model starts the job, does other work meanwhile, and checks back. Both tools return at once, so no turn blocks on a slow call.

## Key points

- Claude sends independent calls in one response; nudge it in the system prompt, or allow at most one with `disable_parallel_tool_use: true`.
- Run consecutive reads concurrently; run each write alone, in the model's order, so later calls see its effect.
- Every tool declares whether it's read-only; the safe default is "write".
- Time out reads, each with its own limit and an actionable error; never cancel a write halfway.
- Use `AsyncAnthropic` for an async loop; turn minute-long work into start and check jobs.
