---
id: m3-context-report
lesson: m3-context-window
title: What fills the window
timeout_s: 90
hints:
  - "count_tokens: `client.messages.count_tokens(model=model, messages=messages, system=system or anthropic.omit, tools=tools or anthropic.omit)`, then `.input_tokens`."
  - "context_report: `base = count_tokens(client, model, PROBE)`. The system part is `count_tokens(client, model, PROBE, system=system) - base` (0 when there is no system prompt); the tools part works the same way. Then count the whole request and give the rest to `messages`."
  - "ensure_room: `if report.total + reserve > window: raise ContextFullError(...)`, with the message built by an f-string."
---
Measure what one request puts into the context window, part by part, with the API's own token counter.

Edit **`context.py`** and implement:

1. **`count_tokens(client, model, messages, *, system="", tools=None) -> int`**: the request's input tokens from `client.messages.count_tokens` (same arguments as `messages.create`, without `max_tokens`). Send only the parts that are present: for an empty `system` or no `tools`, pass `anthropic.omit`, which leaves the field out of the request.
2. **`context_report(client, model, messages, *, system="", tools=None) -> ContextReport`**: split the request's tokens into three parts. `count_tokens` only counts whole requests, so measure the difference (the lesson's "Which part is big?" explains why). Measure the system prompt and the tools each on their own, next to the given one-word message `PROBE`, and subtract the count of `PROBE` alone. The messages get the rest: the whole request's count minus the other two parts. A missing part counts as 0, with no call for it.

   ```
   count(PROBE)                  =    13
   count(PROBE + system)         =    22   -> system   =  22 - 13 =   9
   count(PROBE + tools)          =   413   -> tools    = 413 - 13 = 400
   count(system + tools + msgs)  =   442   -> messages = 442 - 9 - 400 = 33
   ```

   Tokens the API adds to every request end up in `messages`; that's fine for a report.
3. **`ensure_room(report, window, reserve)`**: check **before** a call that the request leaves `reserve` tokens for the answer. When `report.total + reserve > window`, raise `ContextFullError` with exactly this message; otherwise return `None`:

   ```
   Context full: 1001 tokens + 1000 reserved for the answer > 2000 window.
   ```

Given: `CONTEXT_WINDOW` (window sizes per model), `PROBE`, `ContextReport` (with a `total` property) and `ContextFullError`.

**Run** measures a recorded session of your Research Assistant from lesson 2.6 (`transcript.json`: one search, then two documents read) with real token counts, call by call, and then tries it in a pretend 2,000-token window. Counting tokens is free, so this Run costs nothing. **Check** uses a fake API that counts by a simple rule, described in the tests.
