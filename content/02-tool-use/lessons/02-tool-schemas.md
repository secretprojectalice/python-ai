---
id: m2-tool-schemas
title: Tools from code, validated
minutes: 15
---
# Tools from code, validated

> **Why this matters for agents:** a hand-written JSON schema is a second copy of your function's signature, and copies drift: someone adds a parameter, renames one, changes a default, and the model keeps calling the old shape. And whatever the schema says, a tool's input is **model output**: it can be the wrong type, out of range, or missing a field. Generating schemas from code and validating every input before it runs fixes both problems, and it's exactly what the SDK's tool helpers do for you.

## The function already knows its schema

Type hints and a docstring hold everything a tool definition needs. `inspect` reads them (lessons 0.1 and 0.2), and Pydantic turns them into JSON Schema:

```python
import inspect
from pydantic import Field, create_model

def search(query: str, limit: int = 5) -> str:
    """Search the library.

    Args:
        query: Keywords.
        limit: Most results.
    """

params = inspect.signature(search).parameters        # names, type hints, defaults
Model = create_model("search",
                     query=(str, Field(description="Keywords.")),
                     limit=(int, Field(5, description="Most results.")))
Model.model_json_schema()
# {'properties': {'query': {'description': 'Keywords.', 'title': 'Query', 'type': 'string'},
#                 'limit': {'default': 5, 'description': 'Most results.', 'title': 'Limit', 'type': 'integer'}},
#  'required': ['query'], 'title': 'search', 'type': 'object'}
```

How Python types map to JSON Schema:

| Type hint | JSON Schema |
|---|---|
| `str`, `int`, `float`, `bool` | `string`, `integer`, `number`, `boolean` |
| `list[str]` | `{"type": "array", "items": {"type": "string"}}` |
| `Literal["newest", "oldest"]` | `{"type": "string", "enum": ["newest", "oldest"]}` |
| `date` | `{"type": "string", "format": "date"}` |
| `int \| None = None` | `{"anyOf": [{"type": "integer"}, {"type": "null"}], "default": null}` |
| no default | listed in `"required"` |

Pydantic adds a `title` to everything; the model doesn't need them, so strip them before sending.

## Validate before you run

The same Pydantic model that produced the schema can check the input:

```python
from pydantic import ValidationError

try:
    valid = Model.model_validate(block.input)       # {"query": "memory", "limit": "five"}
except ValidationError as e:
    ...  # limit: Input should be a valid integer, unable to parse string as an integer
```

On success you get **converted** values: `"2026-03-01"` becomes a `date`, defaults are filled in. On failure, don't run the function. Send the problems back as a tool result with `"is_error": true`, naming each field and what was expected, and ask the model to fix the input. It's the validate, feed back, retry pattern from lesson 1.3, applied to every tool call. Use `extra="forbid"` so an unknown field such as `"sort"` is reported instead of silently ignored.

## Strict tool use

Add `"strict": true` to a tool definition, and the API guarantees that the model's `tool_use` input **matches the schema**: right types, required fields present, no extra fields, `enum` values respected.

```python
{"name": "search", "description": "...", "input_schema": schema, "strict": True}
```

It comes with rules:

- Every object needs `"additionalProperties": false` (Pydantic sets it with `extra="forbid"`).
- Supported: basic types, `enum`, `const`, `anyOf`, `default`, `$ref`, string formats such as `date`. **Not supported:** `minimum`/`maximum`, `minLength`/`maxLength`, and other numeric and string constraints. A raw schema with them gets a `400`.
- Limits per request: at most 20 strict tools, 24 optional parameters and 16 union-type (`anyOf`) parameters in total.
- A new schema is compiled on its first use, which adds latency once; it's cached for 24 hours.

Strict mode and forced tool use are separate settings. Forcing (`tool_choice` `{"type": "tool", "name": "search"}` or `{"type": "any"}`) used to give two things: a **guaranteed call**, and inputs that match the schema. Some current models no longer accept forcing: on Opus 5.5 and Sonnet 5.5 it returns a `400` (Haiku 5.5 still accepts it), with or without `strict`. On those models:

- the **call** is no longer guaranteed: use `tool_choice` `auto` (the default), ask for the tool in the prompt ("Use search_papers to find..."), and check that a `tool_use` block came back;
- the **valid inputs** you still get, with `strict: true`.

## Strict mode doesn't replace validation

Strict guarantees the **shape**, not that the values make sense. Keep validating in code:

- **Ranges and lengths** can't be in a strict schema, so `Annotated[int, Field(ge=1, le=10)]` is checked by your validation, and you mention the range in the description ("1 to 10") so the model knows it.
- **Business rules**: an id that must exist, an end date after a start date.
- **Other callers**: tests, older models, non-strict tools, your own code.

## The SDK does this too

The Anthropic SDK's tool runner (a beta helper) builds the spec from a decorated function, its type hints and its docstring's `Args:` section, validates the input, and runs the loop:

```python
from anthropic import beta_tool

@beta_tool
def search(query: str, limit: int = 5) -> str:
    """Search the library.

    Args:
        query: Keywords.
        limit: Most results.
    """
    ...

runner = client.beta.messages.tool_runner(model=model, max_tokens=2000, tools=[search],
                                          messages=[{"role": "user", "content": "..."}])
final = runner.until_done()
```

In the exercise you build the core of `@tool` yourself, so the helper holds no surprises, and so you can add your own rules: here, refusing to build a tool that has no docstring or an undocumented parameter.

## Key points

- Generate tool schemas from type hints and docstrings; one source of truth can't drift.
- Validate every tool input with the same model; send errors back with the field and what's expected; never run the function on invalid input.
- `strict: true` guarantees schema-valid input; it needs `additionalProperties: false` and rejects ranges and length limits.
- Strict mode checks shape, not meaning: keep ranges and business rules in code, and describe them for the model.
- The SDK's `@beta_tool` and tool runner do the same: build the spec, validate, loop.
