---
id: m3-compact
lesson: m3-compaction
title: Compacting a long session
timeout_s: 180
hints:
  - "find_cut: `assistant = [i for i, m in enumerate(messages) if m[\"role\"] == \"assistant\"]`, then `assistant[-keep_turns]`, or 1 when `len(assistant) <= keep_turns`."
  - "compact: `head, tail = messages[:cut], messages[cut:]`. The summary call's messages are `[*head[:-1], add_text(head[-1], SUMMARY_PROMPT)]`; pass `tool_choice={\"type\": \"none\"}` next to the usual arguments."
  - "The loop TODO is two lines: `if context_size(response.usage) > COMPACT_AT:` then `messages = compact(client, model, task, system, tool_specs, messages, KEEP_TURNS)`."
---
`agent.py` is lesson 3.3's research agent, without clearing. Its history grows with every turn: the pages it read, and its own notes. Make it compact the history once the context gets too big: the older turns become a summary, the newest stay word for word.

Given: `tools.py`, `sources.py` and `research.py` (lesson 2.4's search and read tools over the corpus), `COMPACT_AT`, `KEEP_TURNS`, `SUMMARY_PROMPT`, `SUMMARY_HEADER`, `context_size(usage)`, `add_text(message, text)`, and the `Call` and `Result` classes. As in lesson 3.3, every message in `messages` is a dict: the task's `content` is a string, every later message's `content` is a list of blocks.

Edit **`agent.py`**:

1. **`find_cut(messages, keep_turns) -> int`**: the index where the kept tail starts: the `keep_turns`-th assistant message from the end. For example, with the roles

   ```
   index:  0     1          2     3          4     5          6
   role:   user  assistant  user  assistant  user  assistant  user
   ```

   `keep_turns=2` gives 3 and `keep_turns=1` gives 5. If there are `keep_turns` or fewer assistant messages, return 1 (right after the task): there's nothing to summarize.

2. **`compact(client, model, task, system, tool_specs, messages, keep_turns) -> list`**: cut at `find_cut(messages, keep_turns)`. If the cut is 1, return `messages` as they are, with no model call. Otherwise:
   1. **The summary call.** `client.messages.create` with `model`, `max_tokens=1024`, the same `system` and `tools=tool_specs` as the agent's calls, `tool_choice={"type": "none"}` and `cache_control={"type": "ephemeral"}`. Its `messages` are the messages before the cut, with `SUMMARY_PROMPT` added as a text block at the end of the last one (`add_text` does that, without changing the original).
   2. **The new history.** The summary is the response's text. Return a new list: one user message whose `content` is the task, a blank line, `SUMMARY_HEADER`, a line break and the summary, followed by the messages from the cut on, unchanged. For the task `What breaks the cache?` and the summary `Read [prompt-caching]: ...`, the first message's content is:

      ```
      What breaks the cache?

      Summary of the work so far:
      Read [prompt-caching]: ...
      ```

3. **`run_agent`**, the `TODO` after the tool results are added: if this call's context (`context_size(response.usage)`) was bigger than `COMPACT_AT`, replace `messages` with what `compact(client, model, task, system, tool_specs, messages, KEEP_TURNS)` returns.

**Run** asks one question with your key and the model from your profile, for about a cent. It prints each call's context size and message count: watch both drop after a compaction. **Check** replays hand-written responses and checks the requests your agent sends.
