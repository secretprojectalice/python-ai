---
id: m3-compaction
title: Compaction
minutes: 15
---
# Compaction

> **Why this matters for agents:** clearing (lesson 3.3) removes old tool results, but a long session keeps growing: the model's notes, its tool calls, the user's follow-ups. Compaction replaces the older part of the conversation with a summary, so an agent can work for hours without filling the window. It's how coding agents keep going on long tasks.

## What compaction does

Compaction cuts the conversation in two:

- the **head**, the older turns, which become a short summary written by the model;
- the **tail**, the newest few turns, which stay word for word, because the model is still working with them.

```
before:  [task][turn 1][turn 2][turn 3][turn 4][turn 5]
                \________ head ________/\___ tail ___/

after:   [task + summary of turns 1-3][turn 4][turn 5]
```

Compared with clearing:

| | Clearing (3.3) | Compaction (3.4) |
|---|---|---|
| Removes | Old tool results only | Everything before the cut |
| Keeps | The model's notes and every call | A summary and the newest turns |
| Costs | One cache miss | One cache miss and one more model call |
| Loses | Details the model can fetch again | Whatever the summary leaves out |

Clear first, because it's free. Compact when clearing no longer keeps the context small enough.

## Where to cut

The rules from lesson 3.3 still hold: every `tool_use` needs its `tool_result` in the next message. Cut in the wrong place and the tail starts with a result whose call was summarized away, and the API rejects the request.

The safe rule: **the tail starts at an assistant message.** Every tool result then follows its own call inside the tail. With `keep_turns=2`:

```
index:  0     1          2       3          4       5          6
role:   user  assistant  user    assistant  user    assistant  user
        task  search     result  read       page    read       page
                                 ^ cut: the 2nd assistant message from the end
```

The head is messages 0 to 2; the tail is 3 to 6. A turn is one assistant message and the tool results after it, so the tail keeps whole turns.

## The summary call

First split the messages at the cut:

```python
cut = find_cut(messages, keep_turns)  # 3 in the example above
head = messages[:cut]  # messages 0-2: the task, the search, its result -> summarized
tail = messages[cut:]  # messages 3-6: the newest 2 turns -> kept word for word
```

The model writes the summary of `head` in one more call. It needs to see the head, then read an instruction. The head always ends with a user message (the cut is at an assistant message, so the message before it is the user's), here the search result. A new user message with the instruction would make two user messages in a row, so the instruction goes **into** that last message instead, as one more text block:

```python
head[:-1]  # messages 0-1, as they are
add_text(head[-1], SUMMARY_PROMPT)  # message 2 + the instruction as a text block

# together, the summary call's messages:
# 0  user       "What breaks the cache?"
# 1  assistant  [text "I'll search first.", tool_use search]
# 2  user       [tool_result "1. [prompt-caching] ...", text "Stop the research ... summarize ..."]
```

`add_text` returns a copy: the agent's own `messages` stay as they were.

The whole call:

```python
response = client.messages.create(
    model=model,
    max_tokens=1024,
    system=system,  # the same as the agent's calls
    tools=tool_specs,  # the same: the head has tool_use blocks
    messages=[*head[:-1], add_text(head[-1], SUMMARY_PROMPT)],
    tool_choice={"type": "none"},  # write text, don't call tools
    cache_control={"type": "ephemeral"},
)
```

Why it looks like this:

- **The same system prompt and tools, and the head as it was.** Up to the end of the search result, this request is identical to the agent's call 2, so it can read all of that from the cache (lesson 3.2) instead of paying for it in full. Only the instruction is new.
- **The instruction is the last block**, so it's the last thing the model reads.
- **`tool_choice={"type": "none"}`**: the tools must be defined because the head has `tool_use` blocks, but the model can't call them. It has to answer with text.

## What a good summary keeps

The summary is all that's left of the head, so the instruction says exactly what to keep. For a research agent:

```
Stop the research for a moment and summarize the work so far for yourself, in at most
eight lines: what you searched for, which documents you read and what each one says that
matters for the question (with its id in square brackets), and what is still open.
Don't call any tools.
```

- **Sources with their ids.** Without `[prompt-caching]` in the summary, the final answer can't cite it.
- **What's still open**, so the agent goes on where it stopped instead of starting over.
- **A length limit.** A summary as long as the head saves nothing.

A summary drops details: an exact number, a quote. Make sure what the answer needs is in the summary, and if a detail is lost, the model can read the page again.

## The new history

The summary goes into the first message, after the task:

```
What breaks the cache?

Summary of the work so far:
Searched for ways to keep the context small; four articles found.
Read [prompt-caching]: a repeated prefix costs a tenth, but the context doesn't shrink.
Open: large tool results, context windows, short-term memory.
```

then the tail, unchanged. The roles still alternate: the first message is the user's and the tail starts with an assistant message.

Keep the original task in a variable and build the first message from it each time. Otherwise the second compaction puts the old summary into the first message again, next to the new one.

## When to compact

Like clearing, compaction changes the start of the conversation, so the next call misses the cache for everything after the system prompt (lesson 3.2). It also costs a model call. So compact rarely, above a threshold read from the last response's `usage`, and keep sending the new history until the next compaction.

| Call | Context | Messages | What happens |
|---|---|---|---|
| 4 | 2,100 | 7 | Over the threshold (2,000): compact |
| (summary) | | | Reads the head from the cache, writes 8 lines |
| 5 | 1,500 | 5 | Summary + 2 turns; a cache miss after the system prompt |
| 6 | 1,850 | 7 | Starts with exactly what call 5 sent: reads it from the cache |

Don't wait until the window is full: the summary call needs the head **and** room for its answer.

## The API can do it for you

The Messages API has compaction as a beta, on Haiku 5.5, Sonnet 5.5 and Opus 5.5. **On demand**, you decide when:

```python
response = client.beta.messages.create(
    model=model,
    max_tokens=4096,
    betas=["compact-2026-09-04"],
    messages=history,
    compaction={"type": "summarize"},
)
# response.stop_reason == "compaction"; response.content == [a compaction block]
```

The response has no answer, only a `compaction` block with the summary and a `signature`. To continue, replace the summarized messages with that assistant message, the block exactly as returned, as the first message, and send the beta header on every later request. A request that still has the old messages before the block fails with a 400. The summary call's tokens are reported under `usage.iterations`.

There's also a form that compacts **at a threshold**, inside a normal request (`compact_20260112` under `context_management`, beta `compact-2026-01-12`). Its trigger starts at 150,000 input tokens by default and can't be set below 50,000. In both forms, `instructions` replaces the default summary prompt completely, so a custom one must ask for everything the default keeps.

You write it yourself here to see the cut, the summary call and the new history. In your own agents, the API is less code, and on models that keep their thinking between turns it's also the safe way: compacting on the client changes earlier turns, which can invalidate the model's earlier thinking blocks; the API's own compaction doesn't.

## Key points

- Compaction replaces the head of the conversation with a summary and keeps the newest turns word for word. Clear first; compact when that isn't enough.
- Cut at an assistant message, so every tool result stays with its call.
- The summary call sends the same system prompt, tools and head (it reads the cache), the instruction last, and `tool_choice={"type": "none"}`.
- Ask for what the agent needs to go on: sources with their ids, findings, what's open, and a length limit.
- Compact rarely, above a threshold, before the window is full; then keep sending the new history. The API's beta compaction does the same on the server.
