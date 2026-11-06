---
id: m1-research-assistant-v1
lesson: m1-project-v1
title: Research Assistant v1
kind: project_step
timeout_s: 180
hints:
  - "`cost_usd`: `input_price, output_price = PRICES[self.model]`, then tokens times price per million, as in lesson 1.1."
  - "`ask`: `checkpoint = len(self.messages)`, append the question, then run the loop inside `try:` / `except BaseException: del self.messages[checkpoint:]; raise`. The loop is lesson 1.4's, with `system=self.system`, `tools=[t.spec() for t in self.tools.values()]` and `messages=self.messages`."
  - "In the loop, before each call: `if self.cost_usd >= self.budget_usd: raise BudgetExceededError(...)`. After each call, add `response.usage.input_tokens` / `output_tokens` to the totals before anything else."
---
Build version 1 of your **Research Assistant**: one class that combines every lesson of this module. You can reuse your code from lessons 1.1 to 1.4.

`tools.py` (the notebook tools, and a `Tool` with a `spec()` method) is given. Edit **`assistant.py`** and implement:

1. `cost_usd`: the session's cost so far, from `PRICES` and the token totals.
2. `ask(question)`: answer one question within the session:
   - Append the question as a `user` message to `self.messages`, which holds the **whole session**: every earlier question, tool call, tool result and answer.
   - Run the agent loop from lesson 1.4 on `self.messages`, sending `system=self.system` and the tools' specs on every call. Results use the same formats as in 1.4: `str(value)` on success; `"Error: unknown tool '<name>'"` or `"Error: <ExceptionType>: <message>"` with `"is_error": True` on failure.
   - **Before** each model call, if `cost_usd >= budget_usd`, raise `BudgetExceededError` without calling.
   - After each call, add its usage to `input_tokens` and `output_tokens`.
   - Return `Reply(text, turns)` as soon as a response's `stop_reason` isn't `"tool_use"`; `turns` is the number of model calls this question took.
   - `max_turns` is the most model calls **per question**. If call number `max_turns` still returns `"tool_use"`, raise `AgentError` whose message includes the number, e.g. `"no final answer after 8 turns"`, without making another call. For example, with `max_turns=2`: call 1 asks for a tool, call 2 asks for a tool again, so you raise `AgentError`.
   - If the question fails, remove everything it added to `self.messages`, then re-raise. A failure is any exception that ends the question: `BudgetExceededError`, `AgentError`, or an exception raised by `client.messages.create` itself, such as `anthropic.OverloadedError` (`529`) or `anthropic.APIConnectionError`. You don't need to catch these by name: roll back on any exception. An exception raised inside a **tool** is not a failure: it becomes an error result and the loop continues, as in lesson 1.4. The token totals keep what was spent.

**Run** holds a 3-question research session with real calls, then prints the notebook and the session's cost. **Check** replays recorded sessions, including a budget that runs out halfway through a question.
