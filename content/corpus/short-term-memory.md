---
title: Short-term memory
tags: [memory, context]
---
Short-term memory is what an agent remembers within one task or conversation. Since the model itself remembers nothing between calls, short-term memory is simply the history your code sends with every request.

## The history is the memory

Each call includes the earlier user messages, the model's replies, its tool calls and their results. If something is not in that history, the model does not know it. This is why a chat application that forgets to append the assistant's reply ends up with a model that keeps repeating itself.

## Managing a growing history

Long tasks produce long histories, and the history has to fit in the context window. Common strategies:

- **Sliding window:** keep only the most recent turns.
- **Summarisation:** replace older turns with a summary written by the model.
- **Selective clearing:** remove old tool results but keep a note of what was called.
- **Scratchpad:** let the agent write key facts to a notes tool, so they survive when old turns are dropped.

## Keep pairs together

When trimming, remove whole exchanges, never half of one. A tool result without the tool request it answers, or a conversation that starts with an assistant message, is invalid input for most APIs.

Short-term memory ends when the task ends. Anything worth keeping for the next task belongs in long-term memory.
