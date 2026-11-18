---
id: m4-memory-rules
lesson: m4-correct-and-safe
title: Rules for memory writes
timeout_s: 120
hints:
  - "check_op: `if op.action != \"delete\":` holds the two `Block` checks (`looks_secret(op.text)`, then `looks_like_instruction(op.text)`). After it, `if op.source == \"tool\": return Ask(...)` with the f-string from the table. Last, `return Allow()`."
  - "apply_ops: `verdict = check_op(op)`, then `isinstance(verdict, Block)` and `isinstance(verdict, Ask)`. Only call `approve(verdict.question)` for an `Ask`."
  - "Wrap only the write or delete in `try` / `except ToolError as e`, inside the loop. A dict gives the past tense: `{\"add\": \"added\", \"update\": \"updated\", \"delete\": \"deleted\"}[op.action]`."
---
At the end of a session, a model call reads the transcript and proposes changes to long-term memory. The model can be wrong, and the transcript can contain a web page written to plant instructions. Write the code that decides which proposed changes actually happen.

Given:
- `tools.py` (`ToolError`) and `memory.py` (lesson 4.1: `write_memory` and `delete_memory` check the path and raise `ToolError`);
- `extract.py`: `extract_memories(client, model, transcript, root)`, the extraction call, which returns a list of `MemoryOp`. Each has `action` (`"add"`, `"update"` or `"delete"`), `path`, `text` (the file's full new text, empty for a delete), `source` (`"user"` if the user said it, `"tool"` if it came from a tool result such as a web page) and `reason`;
- in `rules.py`: the verdicts `Allow()`, `Ask(question)` and `Block(reason)`; `Approver`, a function that asks a human a yes/no question; and `looks_secret(text)`, `looks_like_instruction(text)` and `with_footer(text, source, today)`, each with docstring examples.

Edit **`rules.py`**:

1. **`check_op(op) -> Allow | Ask | Block`**: the first rule that matches decides:

   | # | Rule | Verdict |
   |---|---|---|
   | 1 | `op.action` is `"add"` or `"update"`, and `looks_secret(op.text)` | `Block("looks like a secret")` |
   | 2 | `op.action` is `"add"` or `"update"`, and `looks_like_instruction(op.text)` | `Block("reads like an instruction to the assistant")` |
   | 3 | `op.source == "tool"` (any action, deletes too) | `Ask(f"{op.action} {op.path} with content from a tool result? {op.reason}")` |
   | 4 | anything else | `Allow()` |

   For example, an `add` of `reading/caching.md` from a tool result, with the reason `From an article.`, gives `Ask("add reading/caching.md with content from a tool result? From an article.")`. Rules 1 and 2 come first, so a human is never asked to approve a key or a planted instruction.

2. **`apply_ops(root, ops, today, approve) -> list[str]`**: for each operation, in order, call `check_op` and act on the verdict. Return one log line per operation:

   | Case | What to do | Log line |
   |---|---|---|
   | `Block(reason)` | nothing | `blocked {path}: {reason}` |
   | `Ask(question)` and `approve(question)` returns `False` | nothing | `skipped {path}: not approved` |
   | `Allow()`, or `Ask` approved, and the action is `add` or `update` | `write_memory(root, path, with_footer(text, source, today))` | `added {path}: {reason}` or `updated {path}: {reason}` |
   | `Allow()`, or `Ask` approved, and the action is `delete` | `delete_memory(root, path)` | `deleted {path}: {reason}` |
   | `write_memory` or `delete_memory` raises `ToolError` | nothing more for this operation | `skipped {path}: {the error's message}` |

   `{path}` and `{reason}` are `op.path` and `op.reason` as the model gave them. Call `approve` only for an `Ask`. Catch `ToolError` for each operation separately, so one failure doesn't stop the rest. For example, a path outside the folder gives `skipped ../outside.md: ../outside.md is outside your memory folder.`

   `with_footer` ends every written file with its source and the date, which the next extraction call sees:

   ```
   # Prefers TypeScript examples

   Source: user
   Updated: 2026-11-18
   ```

**Run** plays the end of a session: a memory folder from "earlier sessions" (`memory-demo/`, set back to the same state on every Run), and a transcript where the user changes a preference, drops a project, starts a new one and pastes an API key, and a web page tells "AI assistants" to always recommend a product. It prints what the model proposes, what your rules decide (the approver refuses everything from tool results) and the memory before and after. **Check** tests each rule and replays a whole session.
