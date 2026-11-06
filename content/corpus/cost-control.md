---
title: Controlling agent costs
tags: [cost, tokens, budget]
---
Agents make many model calls per task, and each call pays for its whole input again. A careless agent can cost a hundred times more than a single call that answers the same question. Cost control is part of the design, not an afterthought.

## Where the money goes

- **Input tokens** dominate in agents: system prompt, tool definitions and a history that grows every turn are sent on every call.
- **Output tokens** cost more per token but are usually fewer, although long reasoning adds up.
- **Number of turns:** every extra loop iteration repeats the whole input.

## Levers

- **Pick the smallest model that does the job,** and reserve larger models for hard steps such as planning.
- **Trim tool results and history** so later turns stay small.
- **Use prompt caching** for the stable beginning of the prompt.
- **Cap turns and tokens** per task, and stop with a clear message when a cap is hit.
- **Batch** work that does not need an immediate answer, where the API offers discounted batch processing.

## Budgets

Set a budget per run and per user, and check it before each model call, not after the run. Usage reported with each response gives exact token counts; multiply them by the model's prices to track spend as the run progresses. Show the cost to whoever pays for it: developers make better trade-offs when they can see them.
