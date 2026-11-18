---
id: m4-memory-files
title: Memory as files
minutes: 15
---
# Memory as files

> **Why this matters for agents:** a model doesn't learn from your conversations. Every session starts from zero: your name, your preferences, the project you described yesterday, all gone. Long-term memory is how an agent carries what it learned into the next session, and the simplest kind that works well is a folder of small files the agent edits itself.

## Memory lives outside the model

The model's weights don't change while you use it. Anything an agent "remembers" is text that your code saved somewhere and puts back into the context later. Module 3 kept one session's context small; long-term memory is about what survives **between** sessions.

What's worth keeping falls into three kinds:

| Kind | Example | Used for |
|---|---|---|
| Facts and preferences | "Prefers short answers with one code example." | Every answer |
| Episodes | "On 12 Nov we compared caching and compaction; caching won for short sessions." | Picking up where you left off |
| Procedures | "Before citing a source, check it was actually read." | Doing a recurring task better |

## Memory as files

Give the agent a folder and four tools: `list_memories`, `read_memory`, `write_memory`, `delete_memory`. Each file holds one topic, starting with a one-line summary:

```
memory/
  preferences.md          # Prefers short answers with one code example
  projects/assistant.md   # Building a research assistant in Python
```

Why files rather than a database:

- **The model already knows how to use them.** Paths, overwrite, delete: no query language to explain.
- **You can read them.** Open the folder and see exactly what the agent believes about you; fix or delete a file by hand.
- **They diff.** Keep the folder in git and every change to memory is reviewable.

Claude has the same idea built in: the **memory tool** (`{"type": "memory_20250818", "name": "memory"}`) lets the model view, create, edit, rename and delete files under `/memories`. It runs on your side, like any tool: the model sends the commands, and your code carries them out on your own storage. You write your own small version here, so you see every part, including the part that's easy to get wrong.

## Path safety: the model chooses the path

`write_memory(path, text)` takes `path` from the model, and the model's input can come from anywhere: the user, a web page it read, a document. A path is an attack waiting to happen:

```
../secret.md            climbs out of the folder
notes/../../secret.md   the same, hidden in the middle
/etc/passwd.md          an absolute path ignores the folder entirely
%2e%2e/secret.md        "../" URL-encoded, in case your check only looks for ".."
link.md                 a link inside the folder that points outside it
```

Checking for `".."` in the string catches only the first two. The reliable rule works on the **result**, not the input:

1. Decode the path (`unquote`), so encoded tricks become plain ones.
2. Reject absolute paths.
3. Resolve `root / path` (`Path.resolve()` follows every `..` and link) and check that the result is still inside the resolved root (`is_relative_to`).

```python
file = (root / unquote(path)).resolve()
if not file.is_relative_to(root.resolve()):
    raise ToolError(f"{path} is outside your memory folder.")
```

The same check belongs in every tool that takes a path from a model: file readers, upload handlers, report writers.

## When to load memory

Two ways to put memory into the context:

- **All of it, at the start.** The first message begins with an index, one line per file:

  ```
  Your memory (files saved in earlier sessions; read one with read_memory):
  - preferences.md: Prefers short answers with one code example
  - projects/assistant.md: Building a research assistant in Python

  How should I store what my agent learns about a user?
  ```

  The model sees what exists without a tool call, and the first lines are often all it needs.

- **On demand.** For anything longer, the model calls `read_memory` when a file looks relevant.

Most agents do both: a short index up front, details on demand. The index goes into the **first message**, not the system prompt: memory changes between sessions, and the system prompt is the part every session should share, so it stays cached (lesson 3.2).

## Key points

- A model doesn't learn while you use it: long-term memory is text your code saves and puts back into the context.
- Keep facts, episodes and procedures as small files, one topic each, starting with a one-line summary.
- Any tool that takes a path from the model must check the resolved path is inside its folder: decode, reject absolute paths, resolve, then `is_relative_to`.
- Start each session with a short index of memory in the first message; read the details on demand.
