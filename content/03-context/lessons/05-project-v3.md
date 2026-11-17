---
id: m3-project-v3
title: "Project: Research Assistant v3"
minutes: 20
---
# Project: Research Assistant v3

> **Why this matters for agents:** caching, clearing and compaction each work on their own, as you saw in lessons 3.2 to 3.4. In a real assistant they meet the rest of the code: the budget, the rollback of failed questions, a session of many questions. That's where the bugs are, and they're silent: the budget stops protecting you, or a failed question quietly damages the history.

## What you're building

```python
assistant = ResearchAssistant(
    client,
    model=model,
    tools=tools,
    before=[...],
    after=[...],
    approve=ask_the_user,  # v2
    clear_at=50_000,
    keep_last=3,
    compact_at=100_000,  # new
)
reply = assistant.ask("What breaks the cache?")
reply.cost_usd  # this question, cached tokens and any compaction included
assistant.cost_usd  # the whole session, checked against budget_usd
```

You continue **your own** `assistant.py` from v2:

| Part | From |
|---|---|
| Cached system prompt, automatic caching | 3.2 (given: copy in) |
| `call_cost` with cached tokens | 3.2 (given, in `context.py`) |
| `clear_old_results` above `clear_at` | 3.3 (given: copy in) |
| `summarize`, the summary call | 3.4 (given, in `context.py`) |
| Hooks, checked citations, turn cap | v2 |

New in this step, and yours to write: three places where these parts meet the rest of the assistant.

## 1. The budget must count cached tokens

v2 adds up `usage.input_tokens` and prices it. With caching, that field is only the **uncached** part (lesson 3.2). A long session reads most of its input from the cache:

```
one call on Haiku 5.5: input_tokens 50, cache_read_input_tokens 20,000, output_tokens 100

v2's count:  (50 x 0.10 + 100 x 0.50) / 1,000,000                  = $0.000055
call_cost:   (50 x 0.10 + 20,000 x 0.01 + 100 x 0.50) / 1,000,000  = $0.000255
```

v2 counts about a fifth of the real cost here, so if every call looked like this, a `$0.05` budget would let the session spend about `$0.23`. Nothing fails; the bill is just bigger than the limit you set. The fix is to count every call with `call_cost`, the summary call included, because the budget is only as good as what it adds up.

## 2. Rollback must survive a rewritten history

v2 rolls back a failed question by deleting what it added:

```python
checkpoint = len(self.messages)
...
del self.messages[checkpoint:]
```

That assumes a question only **adds** messages. Clearing breaks the assumption: it rewrites results from **earlier** questions. A question that clears and then fails would leave question 1's results as placeholders, though the question that cleared them never happened.

```
before question 2:   [q1][read][caching article][answer]
question 2 clears:   [q1][read][cleared         ][answer][q2][read][cost article]
question 2 fails;
v2's rollback:       [q1][read][cleared         ][answer]      <- damaged
snapshot rollback:   [q1][read][caching article][answer]      <- as it was
```

The fix: keep a copy of the list before the question and put it back on failure.

```python
snapshot = list(self.messages)
...
self.messages = snapshot
```

`list(...)` copies only the list, not the messages in it. That's enough here because nothing changes a message in place: `append` adds to the new list, and `clear_old_results` builds new dicts for what it clears (lesson 3.3). If it changed the blocks directly, the snapshot would hold the same, changed dicts, and the rollback would restore nothing.

## 3. Compact between questions

Lesson 3.4 compacted in the middle of a task, so it had to find a safe cut and keep the newest turns. A chat assistant has a better moment: **between questions**. The last question is answered, the history ends with the assistant's answer, and nothing is half done. So:

- **No cut point.** Summarize the whole history; the summary call's instruction goes in a new user message (`summarize` does that).
- **No tail.** After compaction the history is empty, and the next question's message starts with the summary:

  ```
  Summary of the session so far:
  Q: what is prompt caching? Read [prompt-caching]: the API reuses an unchanged prefix.

  What breaks it?
  ```

- **It happens before the snapshot.** Compaction belongs to the session, not to the question. If the question then fails, the rollback goes back to the compacted history, the summary stays, and the next question starts with it. Compacting again would pay for the same summary twice.

The trigger is the last call's context size (`context_size`, lesson 3.2), stored after every call. Clearing runs inside a question at `clear_at`; compaction runs between questions at a larger `compact_at`, for when clearing isn't enough.

## Run it

`main.py` uses small limits so you see both within three questions. Watch the context size and message count after each question: they grow, drop a little when old results are cleared, and drop to a single message after a compaction. Compare the question's cost with and without a cache hit.

## Key points

- With caching on, `input_tokens` is only part of the input. Count every call, summary calls too, with all three input prices, or the budget doesn't protect you.
- A rollback that deletes "what the question added" fails once anything rewrites earlier messages. Snapshot the list and restore it; it works because clearing builds new dicts instead of changing old ones.
- In a chat, compact between questions: no cut point, no tail, and done before the snapshot so a failed question keeps it.
- Clearing at a lower threshold inside a question, compaction at a higher one between questions.
