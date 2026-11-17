---
id: m3-cached-agent
lesson: m3-prompt-caching
title: Caching in an agent loop
timeout_s: 120
hints:
  - "call_cost: `input_price, output_price, read_price = PRICES[model]`. Use `usage.cache_creation_input_tokens or 0` and `usage.cache_read_input_tokens or 0`: both fields can be `None`."
  - "TODO 1, before the loop: `first = f\"Current time: {clock():%Y-%m-%d %H:%M}\\n\\n{task}\"`, then use `first` as the first message's content."
  - "TODO 2: `system=[{\"type\": \"text\", \"text\": SYSTEM_PROMPT, \"cache_control\": {\"type\": \"ephemeral\"}}]`. TODO 3: one more argument to `messages.create`: `cache_control={\"type\": \"ephemeral\"}`."
---
`agent.py` is a working research agent: it searches the corpus, reads an article and answers. But it never hits the prompt cache: it puts the current time, down to the second, into the system prompt, so the start of every request is different. Make it cache, and count what caching saves.

Given: `tools.py`, `sources.py` and `research.py` (lesson 2.4's search and read tools over the corpus), `PRICES` and `CACHE_WRITE_MULTIPLIER`, `clock()`, and the `Call` and `Result` classes. The loop already records each call's usage in a `Call`.

Edit **`agent.py`**:

1. **`call_cost(model, usage) -> float`**: one call's cost in USD. `PRICES[model]` is `(input, output, cache read)` in USD per million tokens:

   ```
   cost = ( input_tokens                 x input price
          + cache_creation_input_tokens  x input price x CACHE_WRITE_MULTIPLIER (1.25)
          + cache_read_input_tokens      x cache read price
          + output_tokens                x output price ) / 1,000,000
   ```

   The SDK types the two cache fields as optional (`int | None`): count `None` as 0. Example for `claude-haiku-5-5`, with 100 uncached, 2,000 written, 8,000 read and 300 output tokens: `(100 x 0.10 + 2000 x 0.125 + 8000 x 0.01 + 300 x 0.50) / 1,000,000 = 0.00049`.

2. **`run_agent`**, the three `TODO`s:
   1. **The time moves to the first message.** Read `clock()` **once**, before the loop, and start the task message with it: `Current time: ` + the time as `%Y-%m-%d %H:%M` + a blank line + the task. For the task `What breaks the cache?` at 09:30:15 on 13 November 2026, the first message's content is:

      ```
      Current time: 2026-11-13 09:30

      What breaks the cache?
      ```

   2. **The system prompt gets a breakpoint.** Send `SYSTEM_PROMPT` alone, as a list with one text block that has `"cache_control": {"type": "ephemeral"}`. This caches the tools and the system prompt together; they come first in every request.
   3. **The conversation gets automatic caching:** pass `cache_control={"type": "ephemeral"}` to `messages.create` itself, next to `model` and `messages`.

**Run** asks two questions with your key and the model from your profile, for a fraction of a cent in all. It prints each call's input in three parts (uncached, written to the cache, read from the cache), its output, and its cost, then the total next to what the same tokens would have cost without caching. **Check** replays hand-written responses and checks the requests your agent sends.
