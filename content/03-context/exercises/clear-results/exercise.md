---
id: m3-clear-results
lesson: m3-clearing-results
title: Clearing old tool results
timeout_s: 180
hints:
  - "First map each tool_use id to its tool's name: loop over the assistant messages' blocks where `block[\"type\"] == \"tool_use\"`. Then count all tool_result blocks: the first `max(0, total - keep_last)` of them get the placeholder."
  - "Build new dicts instead of changing the old ones: `{**block, \"content\": PLACEHOLDER.format(tool=name)}` for a block and `{**message, \"content\": new_blocks}` for a message. A user message whose content is a string (the task) stays as it is."
  - "The loop TODO is two lines: `if context_size(response.usage) > CLEAR_AT:` then `messages = clear_old_results(messages, KEEP_LAST)`. Reassigning `messages` means every later call starts from the cleared list."
---
`agent.py` is a working research agent that reads several articles for one question. Every page it reads stays in the conversation and is sent again on every later call, long after the model has used it. Make the agent clear old tool results once the context gets too big.

Given: `tools.py`, `sources.py` and `research.py` (lesson 2.4's search and read tools over the corpus), `CLEAR_AT`, `KEEP_LAST`, `PLACEHOLDER`, `context_size(usage)` (lesson 3.2's sum of the three input fields), `count_cleared(messages)`, and the `Call` and `Result` classes. The loop stores the assistant's blocks as plain dicts (`block.to_dict()`), so every message in `messages` is a dict.

Edit **`agent.py`**:

1. **`clear_old_results(messages, keep_last) -> list`**: return a new list of messages in which every `tool_result` block except the newest `keep_last` has `PLACEHOLDER` as its `content`.

   `messages` looks like this: the task is a string, every later message's `content` is a list of block dicts. `tool_use` blocks sit in assistant messages, `tool_result` blocks in user messages, and they're matched by id:

   ```python
   [
       {"role": "user", "content": "What breaks the cache?"},
       {
           "role": "assistant",
           "content": [
               {"type": "text", "text": "I'll search first."},
               {"type": "tool_use", "id": "toolu_01", "name": "search", "input": {"query": "cache"}},
           ],
       },
       {
           "role": "user",
           "content": [
               {
                   "type": "tool_result",
                   "tool_use_id": "toolu_01",
                   "content": "Source: library\n1. [prompt-caching] Prompt caching ...",
                   "is_error": False,
               },
           ],
       },
       {
           "role": "assistant",
           "content": [
               {"type": "text", "text": "Reading prompt-caching."},
               {
                   "type": "tool_use",
                   "id": "toolu_02",
                   "name": "read_document",
                   "input": {"doc_id": "prompt-caching"},
               },
           ],
       },
       {
           "role": "user",
           "content": [
               {
                   "type": "tool_result",
                   "tool_use_id": "toolu_02",
                   "content": "# Prompt caching (page 1 of 3) ...",
                   "is_error": False,
               },
           ],
       },
   ]
   ```

   With `keep_last=1`, the result is the same list except for the first `tool_result`, which becomes:

   ```python
   {
       "type": "tool_result",
       "tool_use_id": "toolu_01",
       "content": "[cleared: call search again if you need this]",
       "is_error": False,
   }
   ```

   The rules:
   - Fill `{tool}` with the name of the `tool_use` block whose `id` is the result's `tool_use_id`. For a cleared search result the content is exactly:

     ```
     [cleared: call search again if you need this]
     ```

   - Each `tool_result` block counts as one, even when one message holds several (parallel calls). With 4 results and `keep_last=2`, the first two are cleared; with `keep_last=0`, all four are; with `keep_last=5`, none are. Careful with slices: `results[:-0]` is empty, not the whole list.
   - Keep every message, and every other key of a cleared block (`tool_use_id`, `is_error`): replace the content, never delete. Text blocks, `tool_use` blocks and the task message stay as they are.
   - Return a new list and leave `messages` as it was. `messages[:]` isn't enough: the copy still holds the same message and block dicts, so changing a block changes `messages` too. Build a new dict for each block you clear, `{**block, "content": ...}`, and for the message that holds it, `{**message, "content": new_blocks}`; reuse everything else.

2. **`run_agent`**, the `TODO` after the tool results are added: if this call's context (`context_size(response.usage)`) was bigger than `CLEAR_AT`, replace `messages` with `clear_old_results(messages, KEEP_LAST)`. Every later call sends the cleared list, so its start stays the same until the next clear.

**Run** asks one question with your key and the model from your profile, for about a cent. It prints each call's context size and how many results were placeholders in it: watch the context drop after a clear. **Check** replays hand-written responses and checks the messages your agent sends.
