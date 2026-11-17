---
id: m3-clearing-results
title: Clearing old tool results
minutes: 15
---
# Clearing old tool results

> **Why this matters for agents:** tool results are usually the biggest part of an agent's context (you measured it in lesson 3.1). A page read at step 2 is still sent at step 20, long after the model used it. Clearing old results keeps the context small, but done carelessly it breaks the API's rules or the prompt cache.

## Old results are dead weight

A research agent reads four articles for one question:

```
call 1: [question]                                                 900 tokens
call 2: [question][search][results]                              1,300
call 3: ... [read prompt-caching][page]                          1,700
call 4: ... [read large-tool-results][page]                      2,100
call 5: ... [read context-windows][page]                         2,500
```

By call 5 the model has long used the search results and the first page: it wrote down what it learned in its own text before moving on. Yet both are sent again, and paid for again, on every call until the session ends. In a long session this is how the window fills up (lesson 3.1).

## Replace, don't delete

Deleting an old result is tempting, but the API checks that every `tool_use` block is answered by a `tool_result` with the same id in the next message. Delete one side of a pair and the request fails with a 400. Delete both and the model sees a conversation where it never made the call, so it may make it again.

Instead, keep the block and its `tool_use_id`, and swap only its content for a short **placeholder**:

```python
# before
{"type": "tool_result", "tool_use_id": "toolu_01", "content": "1. [prompt-caching] Prompt caching\n   ..."}

# after
{"type": "tool_result", "tool_use_id": "toolu_01", "content": "[cleared: call search again if you need this]"}
```

The placeholder has two jobs:

- **Say that something was removed**, so the model doesn't treat an empty result as "the tool found nothing".
- **Say how to get it back.** If the model needs a detail again, it calls the tool again. Re-reading one page costs far less than carrying every page on every call.

## Keep what matters in the model's own words

Clearing works when the knowledge has moved somewhere else first. The exercise's system prompt asks the model to write one sentence about what it learned before each tool call:

```
assistant: The search found four relevant articles; prompt-caching first.  [read_document]
user:      [cleared: call read_document again if you need this]
assistant: Caching makes a repeated prefix cheaper but doesn't make it smaller.  [read_document]
```

Those notes are assistant text, which clearing never touches. The page is gone, but what the model took from it stays, in a sentence instead of 250 tokens.

Clear the **oldest** results and keep the newest few in full: the model is usually still working with the last page it read.

## Clear in batches, because of the cache

Every clear changes an earlier part of the conversation. The cache is a prefix match (lesson 3.2), so the next call misses the cache from the first changed result onward and writes the rest again at 1.25 x the input price.

Clear a little on every call and you pay that on every call: the cache never gets a read. Instead, clear in batches:

1. Let the context grow, and send exactly the same messages each call, so the cache keeps working.
2. Once the context passes a threshold, clear everything except the newest few results, in one go.
3. Keep sending the cleared list. The context is now well below the threshold, so the next clear is many calls away.

| Call | Context | What happens |
|---|---|---|
| 4 | 2,100 | Over the threshold (2,000): clear all but the newest 2 results |
| 5 | 1,700 | One cache miss from the first cleared result on; writes the new version |
| 6 | 1,950 | Starts with exactly what call 5 sent: reads it from the cache |
| ... | | Grows again until the next clear |

Read the threshold from the last response's `usage`: its three input fields together are the size of the request you just sent (lesson 3.2). No extra call is needed.

A common mistake: clearing a **copy** for one request and keeping the full list in the loop. Then the next call sends the full results again, and the call after that clears again. That's two cache misses per call and no saving. Replace the list the loop uses.

## The API can do it for you

The Messages API has a beta feature, **context editing**, that clears old tool results on the server. It works on Haiku 5.5, Sonnet 5.5 and Opus 5.5:

```python
response = client.beta.messages.create(
    model=model,
    max_tokens=1024,
    tools=tool_specs,
    messages=messages,
    betas=["context-management-2025-06-27"],
    context_management={
        "edits": [
            {
                "type": "clear_tool_uses_20250919",
                "trigger": {"type": "input_tokens", "value": 30000},  # when to clear
                "keep": {"type": "tool_uses", "value": 3},  # the newest results stay
                "clear_at_least": {"type": "input_tokens", "value": 5000},
                "exclude_tools": ["save_note"],  # never cleared
            }
        ]
    },
)
for edit in response.context_management.applied_edits:
    print(edit.cleared_tool_uses, edit.cleared_input_tokens)
```

It's the same idea as your code, with a few differences:

- **Server-side.** The API clears the request before the model sees it. Your `messages` list keeps the full results, so you don't change your loop.
- **`clear_at_least`** skips a clear that would remove fewer tokens than this. A small clear costs a cache miss and saves little: the same reason you clear in batches.
- **`exclude_tools`** keeps some tools' results forever, for example notes the model saved on purpose.
- **`applied_edits`** in the response says what was cleared and how many tokens it freed.

The exercise has you write the clearing yourself, so you see exactly what changes in the request. In your own agents, the API version is less code. It is a beta, though, so its fields can still change.

One more reason to prefer the server-side version when thinking is turned on: on some models, editing earlier turns on the client can invalidate the model's earlier thinking blocks; the API's own clearing doesn't.

## Key points

- Old tool results are resent on every call. Clear them once the model has used them.
- Replace the content with a placeholder that says how to get it back. Never delete a `tool_use` or `tool_result`: they come in pairs.
- Have the model write down what it learned before results disappear; clearing never touches its own text.
- Every clear costs one cache miss. Clear in batches: above a threshold, clear all but the newest few, then keep sending the cleared list.
- The API's context editing (`clear_tool_uses_20250919`, beta) does the same on the server, with `trigger`, `keep`, `clear_at_least` and `exclude_tools`.
