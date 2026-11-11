---
id: m2-parallel-turn
lesson: m2-parallel-tools
title: Reads together, writes alone
timeout_s: 120
hints:
  - "plan_batches: keep a list `reads` for the current group of read-only calls. For a read-only block (or an unknown name), append it to `reads`. For a write, first move `reads` into `batches` if it isn't empty, then append `[block]`. After the loop, move any leftover `reads` into `batches`."
  - "run_turn: `for batch in plan_batches(blocks, tools): results += await asyncio.gather(*(run_one(b) for b in batch))`. `gather` keeps each batch in order, and the batches are in order, so the results are too."
  - "run_one: for a write (or an unknown name) just `return await call_tool(tools, block)`. For a read: `try: async with asyncio.timeout(tool.timeout): return await call_tool(tools, block)` and `except TimeoutError:` return the error dict. `asyncio.timeout` cancels the call when time is up."
---
The model asked for several tool calls in one turn. Some only **read**, and can run at the same time. Others **change** something and must run alone, in the order the model gave them.

Edit **`scheduler.py`**. Given in `toolkit.py`: `Tool`, with `read_only` (default `False`) and `timeout` (seconds); and `call_tool(tools, block)`, which runs one `tool_use` block and returns its `tool_result` dict, turning errors into `"is_error": True` results. `tools` maps each tool's name to its `Tool`.

### `plan_batches(blocks, tools) -> list[list[block]]`

Walk the blocks in order:

- Consecutive calls to **read-only** tools go into one batch.
- Each call to a tool with `read_only=False` (a **write**) gets a batch of its own.
- A name that isn't in `tools` counts as read-only: `call_tool` only returns an error for it.

Joining the batches gives back the original list, in the same order. For example, with `R` for read-only and `W` for write:

```
blocks:  search R, search R, save_note W, search R, get_paper R
batches: [search, search], [save_note], [search, get_paper]

blocks:  save_note W, delete_note W
batches: [save_note], [delete_note]
```

No blocks give `[]`.

### `async run_turn(blocks, tools) -> list[dict]`

- Run the batches one after another: a batch starts only after the previous batch has finished. Inside a batch, run all calls **concurrently**.
- Run every call with `call_tool`.
- A **read-only** call gets its tool's `timeout`. When it runs out, cancel the call and return this result instead, where `get_paper` is the tool name and `2.0` is `tool.timeout` as it is:

  ```python
  {"type": "tool_result", "tool_use_id": block.id, "is_error": True,
   "content": "Error: get_paper timed out after 2.0s. Try again later or continue without this result."}
  ```
- A **write** never times out: stopping it halfway could leave a change half made.
- Return one `tool_result` per block, in the same order as `blocks`.

**Run** gives a real agent four library tools: `search_papers`, `get_paper` and `list_notes` read; `save_note` writes. Each turn prints its batches and how long its tools took. One paper never loads, so you'll see a timeout. **Check** tests the batching, the order, the overlap and the timeouts with fake tools; no model calls.
