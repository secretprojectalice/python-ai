---
id: m4-project-v4
title: "Project: Research Assistant v4"
minutes: 20
---
# Project: Research Assistant v4

> **Why this matters for agents:** memory is the first thing your assistant keeps **outside** its messages. Everything v3 does to keep a session correct (rollback, compaction) works on messages. Files on disk don't follow along unless you make them, and the bugs that result are quiet: memory that vanishes after a compaction, or a failed question that still changed what the agent believes about you.

## What you're building

```python
assistant = ResearchAssistant(client, model=model, tools=tools, memory_root=Path("memory"), ...)
reply = assistant.ask("Remember that I prefer TypeScript for code examples.")
reply.memory_log   # ["added preferences.md: Saved during the session."]
end_session(client, model, assistant.messages, root, approve)   # extraction, through your rules
```

| Part | From |
|---|---|
| Memory files, `safe_path`, the memory index (`memory_index`) | 4.1 (given) |
| Extraction and the write rules (`apply_ops`) | 4.2 (given) |
| Caching, budget, clearing, compaction, rollback | v3 (yours) |

New in this step: you wire memory in the obvious way, **watch it break** in a Run, and fix the two bugs where they live.

## Bug 1: compaction forgets memory

The **memory index** is what `memory_index(root)` returns (lesson 4.1): a header, then one line per memory file with its path and first line. It's a table of contents, not the files themselves; the model reads a file in full with `read_memory` when it needs one:

```
Your memory (files saved in earlier sessions; read one with read_memory):
- preferences.md: Prefers TypeScript for code examples
- projects/cli.md: Building a CLI that summarizes pull requests
```

v3 compacts between questions: the history is emptied, and the next question starts with the summary. The index was in the **first** message of the session, so it goes with everything else:

```
before compaction:  [index + question 1][answer][question 2][answer]
after compaction:   [summary + question 3]                   <- no index
```

The model stops knowing what's in memory halfway through the session. Nothing fails, and answers quietly stop following your preferences.

The rule behind the fix: **whatever must survive a context reset has to be put back explicitly.** Compaction, a new session, a cleared context: each is a reset. Anthropic's memory tool tells the model to assume its context can be reset at any moment for this reason. Here the code does it: every first message (a new session, or the first after a compaction) starts with the index, then the summary if there is one, then the question.

## Bug 2: rollback doesn't cover files

v3's rollback restores the messages of a failed question. But `write_memory` already wrote the file:

```
question 2:  model calls write_memory -> file written -> API error -> rollback
afterwards:  messages as before question 2, but memory/notes/... is still there
```

The agent now "remembers" something from a conversation that, as far as the history knows, never happened. The same is true of any side effect an agent causes: an email sent, a row inserted, a file edited. A rollback that covers only messages is not a rollback.

The fix is a small **transaction**: during the question, writes go into a queue. When the question succeeds, the queue is applied; when it fails, the queue is dropped with the messages.

```python
def _queue_write(self, path, text):
    file = safe_path(self.memory_root, path)  # bad paths fail now, for the model
    action = "update" if file.exists() else "add"
    self.pending.append(MemoryOp(action=action, path=path, text=text, source=..., reason=...))
    return f"Queued: {action} {path}. It is saved when this answer is done."
```

Two details make it work:

- **Validate at queue time, apply later.** A bad path should be an error the model sees now, while it can still fix it, not a log line after the answer.
- **One gate for all writes.** The queue is applied through `apply_ops`, the same rules as the end-of-session extraction (lesson 4.2). A write made after the question read a web page gets `source="tool"`, so the rules ask a human. Fix a rule once, and it holds for both paths.

## Seeing bugs on purpose

Both bugs depend on timing: a failure right after a write, a compaction at the wrong moment. Waiting for them to happen in real use is slow and unreliable. `main.py` **triggers them**: an after-hook raises an error right after `write_memory` (a simulated outage), and `compact_at = 1` forces a compaction. Then it checks the result and prints `BUG` or `OK`.

That's a debugging habit worth keeping: when an agent bug depends on timing, write a scenario that forces the timing, and keep it to prove the fix.

## Key points

- Memory is state outside the messages: anything that resets or rolls back the messages must handle it explicitly.
- After every context reset (a new session, a compaction), put the memory index back into the first message.
- Queue side effects during a step and apply them only when it succeeds; validate at queue time, so the model sees errors while it can still act on them.
- Send every memory write, in-session or end-of-session, through the same rules.
- Reproduce timing bugs on purpose: inject the failure, force the threshold, and print what happened.
