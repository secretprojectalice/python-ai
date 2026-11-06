---
id: m1-agent-loop
lesson: m1-agent-loop
title: Write the agent loop
timeout_s: 120
hints:
  - "Before the loop: `specs = [{\"name\": t.name, \"description\": t.description, \"input_schema\": t.input_schema} for t in tools]` and `messages = [{\"role\": \"user\", \"content\": task}]`. Then `for turn in range(1, max_turns + 1):` call `client.messages.create(model=..., max_tokens=..., tools=specs, messages=messages)`."
  - "After each call: `messages.append({\"role\": \"assistant\", \"content\": response.content})`. If `response.stop_reason != \"tool_use\"`, join the text blocks and return `AgentResult(text, str(response.stop_reason), turn)`. If the loop ends without returning, `raise AgentError(f\"no final answer after {max_turns} turns\")`."
  - "For each block with `block.type == \"tool_use\"`, build `{\"type\": \"tool_result\", \"tool_use_id\": block.id, \"content\": str(tool.fn(**block.input))}`; on an unknown name or an exception, use the error text and add `\"is_error\": True`. Append all of them as one `{\"role\": \"user\", \"content\": results}` message."
---
Turn a model into an agent: write the loop that lets it call tools until it can answer.

Edit **`agent.py`** (`Tool`, `AgentResult` and `AgentError` are given) and implement `run_agent(client, task, tools, *, model, max_turns=5, max_tokens=2000)`:

1. Start the history with one user message: the `task`. On **every** call, send `model`, `max_tokens`, the history, and `tools` as a list of `{"name", "description", "input_schema"}` dicts (one per `Tool`, without `fn`).
2. After each response, append `{"role": "assistant", "content": response.content}`: the content **unchanged**, thinking and `tool_use` blocks included.
3. If `stop_reason` is **not** `"tool_use"`, you're done: return `AgentResult` with the joined text blocks, the stop reason, and the number of calls made (`turns`).
4. Otherwise, run **every** `tool_use` block, in order, as `tool.fn(**block.input)`, and append **one** user message whose content is a list of results, one per block:
   - success: `{"type": "tool_result", "tool_use_id": block.id, "content": str(value)}`, for example `"37.0"`;
   - unknown tool: `"content": "Error: unknown tool '<name>'"` plus `"is_error": True`;
   - the tool raises: `"content": "Error: <ExceptionType>: <message>"` plus `"is_error": True`.
5. `max_turns` is the most **model calls** allowed. If the model still wants tools after that many calls, raise `AgentError` whose message includes the number, e.g. `"no final answer after 3 turns"`.

**Run** gives a real agent two tools (`get_population`, and a safe `calculate`) and a question that needs several steps, including a country the tool doesn't know. Watch the tool calls appear, and the turns in the **Trace** panel. **Check** replays a recorded 3-turn run.
