---
title: Context windows
tags: [context, tokens]
---
The context window is everything the model sees in one call: the system prompt, the tool definitions, the conversation so far and the tool results. It is measured in tokens, and every model has a maximum. Anything outside the window does not exist for the model.

## Why bigger is not always better

Long contexts cost more, because every input token is billed on every call, and they take longer to process. Models also attend less reliably to details buried in the middle of a very long context. An agent that keeps appending tool results will eventually be slower, more expensive and less accurate, long before it hits the hard limit.

## What fills the window in an agent

- The system prompt and tool definitions, repeated on every call.
- The conversation history, which grows every turn.
- Tool results, which are often the largest part.

## Keeping the window under control

- **Trim tool results** before they enter the history.
- **Drop or summarise old turns** once they are no longer needed. Summarising, sometimes called compaction, replaces a long stretch of history with a short account of what happened and what was learned.
- **Clear old tool results** while keeping a note that the call happened.
- **Move information out** into memory or files the agent can look up again when needed.

Context engineering, the deliberate choice of what goes into the window and what stays out, is one of the most important skills in building agents that work on long tasks.
