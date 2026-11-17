---
id: m3-research-assistant-v3
lesson: m3-project-v3
title: Research Assistant v3
kind: project_step
previous: m2-research-assistant-v2
timeout_s: 240
uses_search: true
hints:
  - "Budget: in `__init__`, `self.spent_usd = 0.0`; in `_loop`, right after `messages.create`, `self.spent_usd += call_cost(self.model, response.usage)`; `cost_usd` returns `self.spent_usd`. In `ask`, keep `spent_before = self.spent_usd` as the very first line, and set `reply.cost_usd = self.spent_usd - spent_before` before returning."
  - "Rollback: replace `checkpoint = len(self.messages)` with `snapshot = list(self.messages)`, and `del self.messages[checkpoint:]` with `self.messages = snapshot`. Take the snapshot after the compaction step, so a failed question keeps the compaction."
  - "Compaction, at the start of `ask`: `if self.messages and self.last_context > self.compact_at:` call `self.summary, usage = summarize(self.client, self.model, self.system, specs, self.messages)`, add `call_cost(self.model, usage)` to `self.spent_usd`, and set `self.messages = []`. Then `if self.summary and not self.messages:` build the question's content as `f\"{SUMMARY_HEADER}\\n{self.summary}\\n\\n{question}\"`."
---
Version 3 of your Research Assistant keeps a long session small and cheap: it caches, clears old tool results and compacts between questions, and its budget and rollback stay correct while it does. This step starts from **your `assistant.py` from v2** (or v2's reference solution, if you haven't passed it).

Given: everything from v2, and `context.py` with the code from lessons 3.2 to 3.4: `PRICES` as `(input, output, cache read)`, `context_size(usage)`, `call_cost(model, usage)`, `clear_old_results(messages, keep_last)` (returns a new list), `summarize(client, model, system, tool_specs, messages) -> (summary, usage)`, and `SUMMARY_HEADER`.

### Given: copy these into your `assistant.py`

They're lessons 3.2 and 3.3, wired in:

```
from context import SUMMARY_HEADER, call_cost, clear_old_results, context_size, summarize

# __init__: three more keyword arguments, after approve
clear_at: int = 50_000,  # clear old tool results once a call's context is bigger
keep_last: int = 3,  # tool results that stay in full
compact_at: int = 100_000,  # compact before the next question once it's bigger

# __init__: store them, and two more attributes; the system prompt becomes a cached block
self.system = [{"type": "text", "text": system, "cache_control": {"type": "ephemeral"}}]
self.clear_at, self.keep_last, self.compact_at = clear_at, keep_last, compact_at
self.last_context = 0  # context_size of the latest model call
self.summary = ""  # the latest compaction's summary

# _loop: one more argument to messages.create
cache_control={"type": "ephemeral"},

# _loop: right after messages.create
self.last_context = context_size(response.usage)

# _loop: the assistant's blocks as plain dicts, so clear_old_results can read them
self.messages.append(
    {"role": "assistant", "content": [block.to_dict() for block in response.content]}
)

# _loop: after the tool results are appended
if self.last_context > self.clear_at:
    self.messages = clear_old_results(self.messages, self.keep_last)
```

The cached block's text must still be the whole system prompt, `CITATION_RULE` included: `SYSTEM_PROMPT`, a blank line, then `CITATION_RULE`. If your v2 added the rule in `__init__` (`system + "\n\n" + CITATION_RULE`) rather than in the default argument, keep that in the block's `"text"`. Remove your own `PRICES`: `context.py` has the 3-part version.

### Your changes to `assistant.py`

1. **A budget that counts cached tokens.** With caching on, `usage.input_tokens` is only the uncached part, so v2's totals miss most of the input, and the budget check lets the session run on.
   - Replace `self.input_tokens` and `self.output_tokens` with `self.spent_usd = 0.0`, and add `call_cost(self.model, response.usage)` to it after every model call. `cost_usd` returns `self.spent_usd`; the budget check stays as it is.
   - `Reply` gets one more field, after `unverified`: `cost_usd: float = 0.0`, what this question cost: `self.spent_usd` at the end of `ask` minus its value at the very start, so a compaction before the question counts too.

2. **Rollback with a snapshot.** v2 rolls back with `del self.messages[checkpoint:]`. Clearing now rewrites results from **earlier** questions too, so deleting the new messages isn't enough. Before the question, keep a copy of the list: `snapshot = list(self.messages)`. On failure, put it back: `self.messages = snapshot`. `clear_old_results` builds new dicts, so the snapshot still holds the full results. Roll back `read_ids` as before. Tokens already spent stay counted.

3. **Compaction between questions.** At the start of `ask`, before the snapshot:
   - If there are messages and `self.last_context > self.compact_at`: call `summarize(self.client, self.model, self.system, specs, self.messages)`, where `specs` is the same list of tool definitions you pass as `tools=` to `messages.create` (for example `[tool.spec() for tool in self.tools.values()]`): the history has `tool_use` blocks, so the tools must be defined, and the same tools keep the start of the request cacheable. Store the summary in `self.summary`, add the call's cost to `self.spent_usd`, and set `self.messages = []`.
   - If `self.summary` is set and the history is empty, the question's message starts with a header line, `SUMMARY_HEADER` from `context.py` (`"Summary of the session so far:"`), then the summary, a blank line and the question: `f"{SUMMARY_HEADER}\n{self.summary}\n\n{question}"`. The header tells the model that this text is its own earlier work, not part of the question. For the summary `Read [prompt-caching]: ...` and the question `What breaks it?`, its content is:

     ```
     Summary of the session so far:
     Read [prompt-caching]: ...

     What breaks it?
     ```

   Because the compaction happens before the snapshot, a question that fails afterwards rolls back to the compacted history: the summary stays, and the next question starts with it.

Everything else from v2 stays: hooks, checked citations, the turn cap.

**Run** holds a 3-question session with a real model and small limits (`clear_at=3000`, `keep_last=2`, `compact_at=5000`), so you see a clear and a compaction. It prints each answer, its sources, the context size, the message count and the question's cost. **Check** replays hand-written model responses over the corpus.
