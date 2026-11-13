---
id: m3
order: 3
title: Context engineering
summary: Measure what fills the context window, cache the parts that repeat, clear stale tool results and compact long sessions. Ends with version 3 of your Research Assistant, which keeps a long session small and cheap.
---
Every model call sends the whole context again: the system prompt, the tool definitions, the history and every tool result. An agent that works for a while fills it fast, and pays for it on every call. This module is about keeping one session's context small, cheap and useful: what goes in, what can be reused, and what can go.
