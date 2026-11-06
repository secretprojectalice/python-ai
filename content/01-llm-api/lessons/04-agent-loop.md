---
id: m1-agent-loop
title: The agent loop
minutes: 20
---
# The agent loop

> **Why this matters for agents:** this is the lesson where a model becomes an agent. On its own, a model can only write text. Give it **tools**, run the ones it asks for, send back the results, and repeat until it's done: that loop is what every agent framework runs underneath, from the SDK's tool runner to LangGraph. You'll write it by hand once, so you'll always know what's going on inside.

## Describing a tool

A tool is a name, a description, and a JSON schema for its input (the kind of schema you built from type hints in lessons 0.1 and 0.2):

```python
tools = [
    {
        "name": "get_population",
        "description": "Population of a country in millions (2024 estimate). "
        "Use this for any question about how many people live in a country.",
        "input_schema": {
            "type": "object",
            "properties": {"country": {"type": "string", "description": "Country name in English"}},
            "required": ["country"],
        },
    }
]
response = client.messages.create(model=model, max_tokens=2000, tools=tools, messages=messages)
```

The model only sees this description, never your code, so the description is how it decides **when** and **how** to use the tool. Write it like documentation for a new colleague: what it returns, when to use it, what the input means.

## The model asks for a tool

When the model wants a tool, the response has `stop_reason: "tool_use"` and one or more `tool_use` blocks, often after some text (and possibly a thinking block):

```json
"content": [
  {"type": "text", "text": "I'll look up both populations."},
  {"type": "tool_use", "id": "toolu_01A", "name": "get_population", "input": {"country": "Ukraine"}},
  {"type": "tool_use", "id": "toolu_01B", "name": "get_population", "input": {"country": "Poland"}}
],
"stop_reason": "tool_use"
```

Here it asked for **two** calls at once. The model doesn't run anything itself; it waits for your code.

## You send the results back

Two messages go onto the history:

1. The model's turn, **exactly as received**: `{"role": "assistant", "content": response.content}`. Don't rebuild it from the text, and don't drop or edit blocks: the `tool_use` blocks must be there for the results to refer to, and current models check that their thinking blocks come back unchanged.
2. One `user` message with a `tool_result` block for **every** `tool_use` block, matched by `tool_use_id`:

```python
results = []
for block in response.content:
    if block.type == "tool_use":
        value = run_tool(block.name, block.input)
        results.append({"type": "tool_result", "tool_use_id": block.id, "content": str(value)})

messages.append({"role": "assistant", "content": response.content})
messages.append({"role": "user", "content": results})
```

When a tool fails, don't crash the agent and don't hide the failure: return the error as the result, with `"is_error": True`. The model reads it and can try another way, like a person would:

```python
{"type": "tool_result", "tool_use_id": block.id, "content": "Error: unknown country 'Atlantis'", "is_error": True}
```

## The loop

Put it together, and you have an agent:

```python
messages = [{"role": "user", "content": task}]
for turn in range(max_turns):
    response = client.messages.create(model=model, max_tokens=2000, tools=tools, messages=messages)
    messages.append({"role": "assistant", "content": response.content})
    if response.stop_reason != "tool_use":
        break                                    # the final answer (or max_tokens / refusal)
    messages.append({"role": "user", "content": run_tools(response.content)})
```

The model decides how many steps it needs: one call, three, ten. Your code decides how many it **may** take. Always cap the turns: a confused model can call tools forever, and every turn resends the growing history, so cost climbs fast.

## Who decides to call a tool?

By default (`tool_choice` "auto"), the model decides whether to use a tool at all. If it must, say so in the prompt: "Use the get_population tool for population figures." Forcing a specific tool through `tool_choice` returns a `400` on Opus 5.5 and Sonnet 5.5, so steering with the prompt is the portable way, and you should still check whether a call came back.

## Tool inputs are untrusted

`block.input` is model output: it can be wrong, or, once your agent reads web pages and documents, manipulated by someone else's text. Validate it before use (Pydantic again), and never pass it to `eval`, a shell or a SQL string. A calculator tool should parse arithmetic, not run Python. Module 10 returns to this in depth.

## Key points

- A tool = name + description + input schema; the description is what the model reads.
- `stop_reason: "tool_use"` means: run the `tool_use` blocks, possibly several, and send the results back.
- Append the assistant's `response.content` unchanged, then one `user` message with a `tool_result` per `tool_use_id`.
- Report tool failures as results with `"is_error": True`; the model can recover.
- Loop until `stop_reason` isn't `"tool_use"`, and always cap the number of turns.
- Treat tool inputs as untrusted: validate them, never `eval` them.
