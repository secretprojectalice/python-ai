---
id: m1-controlling-output
title: Controlling output
minutes: 15
---
# Controlling output

> **Why this matters for agents:** a chatbot's output is read by a person; an agent's output is read by **code**. Your program needs a decision it can branch on, arguments it can pass to a function, data it can store. That means controlling how long the answer is, where it stops, and above all its **format**, and checking it before you trust it.

## Length: `max_tokens` and effort

`max_tokens` is a **ceiling**, not a target. The model doesn't aim for it; it gets cut off when it reaches it (`stop_reason: "max_tokens"`). To get shorter answers, **ask** for them, in the system prompt or the message: "Answer in at most two sentences."

Current models **think** before answering when a task needs it. Haiku 5.5 does this adaptively, by default. Thinking tokens are billed as output and count toward `max_tokens`, so leave headroom: with a tight limit, the model can run out while still thinking and return little or no text.

The **effort** setting controls how hard the model works, including how much it thinks. Lower effort is faster and cheaper; fine for simple extraction or classification:

```python
client.messages.create(
    model="claude-haiku-5-5",
    max_tokens=1000,
    output_config={"effort": "low"},   # low | medium | high | xhigh | max; Haiku's default: medium
    messages=messages,
)
```

**What about temperature?** If you've used other LLM APIs, you've seen `temperature` for randomness. Current Claude models don't accept non-default values (the API returns `400`), and the current Python SDK removed the parameter. Ask for consistency or variety in the prompt instead. For repeatable tests, use recorded responses, as this course's hidden tests do.

## Where it stops: stop sequences

`stop_sequences` makes the model stop as soon as it writes one of the given strings. The sequence itself is not included in the text:

```python
response = client.messages.create(
    model=model,
    max_tokens=500,
    stop_sequences=["</answer>"],
    messages=[{"role": "user", "content": "Put the final answer in <answer></answer> tags. ..."}],
)
response.stop_reason     # "stop_sequence"
response.stop_sequence   # "</answer>": which one matched
```

Useful when you only need the first part of an answer, or to keep the model from rambling past a marker.

## Format: structured outputs

To get JSON your code can rely on, give the API a **JSON schema**. Structured outputs **guarantee** the answer is valid JSON matching the schema's types and required fields:

```python
SCHEMA = {
    "type": "object",
    "properties": {
        "title": {"type": "string"},
        "year": {"type": "integer"},
    },
    "required": ["title", "year"],
    "additionalProperties": False,   # required on every object
}

response = client.messages.create(
    model=model,
    max_tokens=1000,
    output_config={"format": {"type": "json_schema", "schema": SCHEMA}},
    messages=[{"role": "user", "content": f"Extract the paper's title and year:\n\n{text}"}],
)
raw = "".join(block.text for block in response.content if block.type == "text")
paper = Paper.model_validate_json(raw)
```

> **Thinking blocks come first.** Current models think by default whenever a prompt needs it, so a response, structured or not, can start with a `thinking` block (often with empty text, since thinking is omitted by default). `response.content[0].text` then fails with `'ThinkingBlock' object has no attribute 'text'`. Simple prompts often skip thinking, so a quick test can pass and a real run fail. Always select blocks by `type`, and check `stop_reason` before parsing.

With a schema, the **text** blocks contain JSON matching it. Even simpler, the SDK can build the schema from a Pydantic model and validate the result:

```python
response = client.messages.parse(model=model, max_tokens=1000, messages=messages, output_format=Paper)
paper = response.parsed_output   # a validated Paper
```

**What a schema can't guarantee:**

- **Value checks.** Structured outputs don't support numeric ranges (`minimum`, `maximum`) or string lengths. A `year` will be an integer, but could be `2093`. Pydantic's `Field(ge=1950, le=2026)` catches that; `messages.parse` runs that check for you, after the response arrives.
- **Complete output.** With `stop_reason: "max_tokens"` the JSON may be cut off; with `"refusal"`, it may not match the schema at all. Check `stop_reason` first.

You may see older code that "prefills" the start of the assistant's answer (for example with `{`) to force JSON. Current models reject prefill with a `400`; structured outputs replace it.

## When validation fails: send the error back

When the output fails a check, don't just give up or blindly retry. **Tell the model what was wrong**, the same way you'd correct a colleague: continue the conversation with its answer and the validation error:

```python
messages += [
    {"role": "assistant", "content": raw_json},
    {"role": "user", "content": f"That JSON failed validation:\n{error}\nReturn corrected JSON."},
]
```

The model sees exactly what failed and usually fixes it on the next try. This **validate, feed back, retry** pattern is how agents correct themselves, and you'll use it again for tool arguments in Module 2.

## Key points

- Ask for the length you want; `max_tokens` is only a ceiling, and thinking counts toward it.
- `output_config={"effort": ...}` trades depth for speed and cost; temperature is not available on current models.
- `stop_sequences` stops the answer at a marker; `stop_reason` becomes `"stop_sequence"`.
- Structured outputs (`output_config.format` or `messages.parse`) guarantee schema-valid JSON, but not value ranges, and not after `max_tokens` or `refusal`.
- Validate with Pydantic; on failure, send the error back and let the model correct itself.
