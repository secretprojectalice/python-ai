---
id: m4-research-assistant-v4
lesson: m4-project-v4
title: Research Assistant v4
kind: project_step
previous: m3-research-assistant-v3
timeout_s: 240
uses_search: true
hints:
  - "Fix 1: replace the given `if not self.summary and not self.messages:` block and v3's summary block with one `if not self.messages:` block: start a list with `memory_index(self.memory_root)`, append the summary part if `self.summary`, and join it with the question using `\"\\n\\n\".join(...)`."
  - "Fix 2, tools: `memory_tools(memory_root, write=self._queue_write, delete=self._queue_delete)`. In `_queue_write`, `file = safe_path(self.memory_root, path)` first (a `ToolError` reaches the model as an error), then `\"update\" if file.exists() else \"add\"`."
  - "Fix 2, ask: next to the snapshot, `self.pending, self.read_outside = [], False`; in the `except` block, `self.pending = []` before `raise`; after `_loop` succeeds, `reply.memory_log = apply_ops(self.memory_root, self.pending, date.today(), self.approve)`, then `self.pending = []`. In the loop, `if block.name not in MEMORY_TOOLS: self.read_outside = True`."
---
Version 4 of your Research Assistant remembers you between sessions. This step starts from **your `assistant.py` from v3** (or v3's reference solution). First you wire memory in the simple way, and Run shows you two bugs in a real session. Then you fix each one where it lives, and the same Run shows `OK`.

Given: everything from v3, `memory.py` (lesson 4.1, plus `MEMORY_TOOLS`, `MEMORY_RULE`, `MEMORY_REASON`, and `memory_tools(root, write=None, delete=None)`), `extract.py` and `rules.py` (lesson 4.2: `MemoryOp`, `apply_ops`), and `session_end.py` (`end_session`: the extraction call at the end of a session, through your rules).

### Step 0: wire memory in the simple way (copy in)

```
from pathlib import Path
from memory import MEMORY_RULE, memory_index, memory_tools

# __init__: one more keyword argument, after compact_at
memory_root: Path = Path("memory"),

# __init__: the system prompt gets MEMORY_RULE, after CITATION_RULE:
#   SYSTEM_PROMPT + "\n\n" + CITATION_RULE + "\n\n" + MEMORY_RULE
self.memory_root = memory_root
for tool in memory_tools(memory_root):  # list, read, write, delete: writing at once
    self.tools[tool.name] = tool

# ask: right before v3's "if self.summary and not self.messages:" block
if not self.summary and not self.messages:  # a new session
    question = f"{memory_index(self.memory_root)}\n\n{question}"
```

**Run it now.** The output shows:

```
Scenario 1: a question saves a memory, then fails
  BUG: the failed question left memory/notes/outage-test.md behind
...
Scenario 2: the session is compacted before the next question
  BUG: the first message after compaction has no memory index
```

Scenario 1 fails a question on purpose, right after the model writes memory. Your v3 rollback restores the messages, but the file is already on disk. Scenario 2 forces a compaction: the history is emptied, and the next first message has the summary but no memory. (If the model doesn't call `write_memory` in scenario 1, Run says so; run again.)

### Fix 1: memory survives compaction

Replace the given block and v3's summary block with one: when `self.messages` is empty (a new session, or the first question after a compaction), the question's content is these parts, joined with a blank line (`"\n\n"`):

1. `memory_index(self.memory_root)`;
2. only if `self.summary` is set: `SUMMARY_HEADER`, a line break, then the summary;
3. the question.

After a compaction, with empty memory, the content is:

```
Your memory is empty.

Summary of the session so far:
Q: what is prompt caching? Read [prompt-caching]: the API reuses an unchanged prefix.

What breaks it?
```

### Fix 2: memory writes happen only when the question succeeds

During a question, `write_memory` and `delete_memory` don't touch the folder: they queue a `MemoryOp`. When the question succeeds, the queue goes through `apply_ops` (lesson 4.2's rules); when it fails, the queue is dropped with the messages.

Imports you'll need: `date` (from `datetime`), `MemoryOp` (from `extract`), `apply_ops` (from `rules`), and `safe_path`, `MEMORY_TOOLS`, `MEMORY_REASON` (from `memory`).

1. In `__init__`: `self.pending: list[MemoryOp] = []` and `self.read_outside = False`, and register the tools with your own functions: `memory_tools(memory_root, write=self._queue_write, delete=self._queue_delete)`.
2. **`_queue_write(self, path, text) -> str`**: call `safe_path(self.memory_root, path)` first, so a bad path raises `ToolError` and the model gets the error at once. The action is `"update"` if that file exists, otherwise `"add"`. **`_queue_delete(self, path) -> str`**: `safe_path` first too; the action is `"delete"` and the text `""`.
3. Both append `MemoryOp(action=..., path=path, text=..., source=..., reason=MEMORY_REASON)` to `self.pending`, where `source` is `"tool"` if `self.read_outside` is true, otherwise `"user"`, and return `Queued: {action} {path}. It is saved when this answer is done.`
4. Where your loop runs the tools (`_loop` in the reference solution), after each tool call, so inside the `if block.type == "tool_use":` branch (text and thinking blocks have no `name`): if `block.name` is not in `MEMORY_TOOLS` (a search, a document read, a note), set `self.read_outside = True`. A memory write after that may carry content from a web page, so the rules will ask a human.
5. In `ask`, next to the snapshot: `self.pending = []` and `self.read_outside = False`. On failure: `self.pending = []`, then re-raise. On success: `reply.memory_log = apply_ops(self.memory_root, self.pending, date.today(), self.approve)`, then `self.pending = []`.
6. `Reply` gets one more field, after `cost_usd`: `memory_log: list[str] = field(default_factory=list)`.

For example, a question that saves `preferences.md` and succeeds returns `reply.memory_log == ["added preferences.md: Saved during the session."]`, and the file ends with `Source: user` and today's date.

Everything else from v3 stays: caching, the budget, clearing, compaction, rollback.

**Run** shows both scenarios with `OK`, saves your preference, and ends the session with an extraction call through your rules. **Run again**: the next session starts with what this one saved. **Check** replays hand-written responses.
