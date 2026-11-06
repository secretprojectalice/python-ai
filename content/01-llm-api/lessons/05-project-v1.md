---
id: m1-project-v1
title: "Project: Research Assistant v1"
minutes: 15
---
# Project: Research Assistant v1

> **Why this matters for agents:** real agents aren't one function; they're a few simple parts that must work together without leaking money or corrupting their own memory. This project step combines everything from this module into the first version of the **Research Assistant** you'll grow through the whole course.

## What you're building

A `ResearchAssistant` you can hold a research session with:

```python
assistant = ResearchAssistant(client, model=model, tools=notebook.tools(), budget_usd=0.05)
assistant.ask("What are the main kinds of agent memory? Save a note with the key points.")
assistant.ask("What did we note so far?")       # remembers the session
print(assistant.cost_usd)                         # what the session has cost
```

Every part comes from a lesson in this module:

| Part | From |
|---|---|
| The call, text blocks, usage and cost | 1.1 |
| A conversation that persists across questions; a system prompt; consistent history on failure | 1.2 |
| Checking `stop_reason` before trusting the output | 1.3 |
| The tool loop with a turn cap and error results | 1.4 |

The one new idea is a **budget**.

## Budgets: stop before you spend

An agent decides for itself how many calls to make, so it decides how much to spend. A cap on turns limits one question; a **budget** limits the whole session. Check it **before** each model call, not after: once a call is made, the money is spent.

```python
if self.cost_usd >= self.budget_usd:
    raise BudgetExceededError(f"spent ${self.cost_usd:.4f} of ${self.budget_usd:.4f}")
```

The platform has a monthly budget too (on your profile page), but it only warns; an agent in production needs its own hard stop.

## One history, many questions

In lesson 1.4, each run started fresh. An assistant keeps **one** history for the whole session: every question, every tool call and result, every answer. That's what lets it answer "What did we note so far?" or "Explain the second one in more detail."

That history is also the assistant's biggest liability. If a question fails halfway (the turn cap, the budget, an API error), the history may end with a `tool_use` that never got its `tool_result`, and **every** later request would be rejected. So treat each question like a transaction: remember where the history was, and on any failure, put it back.

```python
checkpoint = len(self.messages)
try:
    ...                               # the agent loop
except Exception:
    del self.messages[checkpoint:]    # roll back this question's messages
    raise
```

Usage is **not** rolled back: those tokens were spent.

## The system prompt

The starter gives the assistant a system prompt with a role, rules and the reasons behind them (lesson 1.2). Read it before you start, and once your assistant works, try changing it and see how the answers change.

## What comes next

Module 2 gives the assistant real tools, web search and documents, and Module 3 keeps its growing history under control. The code you write now is the base: later project steps start from this step's reference solution, so you can always continue even if you skip ahead.

## Key points

- An assistant keeps one history across questions; that's its working memory.
- A failed question must leave the history as it was: roll back to a checkpoint.
- Check the budget **before** each model call; turn caps limit a question, budgets limit a session.
