---
title: Long-term memory
tags: [memory, storage, retrieval]
---
Long-term memory lets an agent carry information from one session to the next: a user's preferences, facts it has verified, lessons from earlier mistakes. Because the model cannot learn during use, long-term memory is always external storage that the agent reads and writes through code or tools.

## Kinds of memory

- **Facts about the user or the world:** "prefers answers in metric units", "the project uses PostgreSQL 16".
- **Episodes:** what happened in past sessions, such as the questions asked and the answers that worked.
- **Procedures:** instructions the agent has refined over time, for example a checklist for a recurring task.

## Writing memories

Memories can be written explicitly through a tool ("remember that ...") or extracted automatically at the end of a session by a model call that picks out what is worth keeping. Automatic extraction needs care: storing every passing remark fills memory with noise.

## Reading memories

Small memories can be loaded into the system prompt at the start of every session. Larger ones are searched: by keyword, by embedding similarity, or by structured queries. The retrieved items are added to the context when they are relevant.

## Keeping memory healthy

Memories go stale and sometimes contradict each other. Record when each one was written, prefer newer information, allow the agent or the user to update and delete entries, and never store secrets in memory that ends up in prompts or logs.
