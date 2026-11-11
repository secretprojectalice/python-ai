---
id: m2-tool-decorator
lesson: m2-tool-schemas
title: A @tool decorator with validation
timeout_s: 120
hints:
  - "Docstring: `doc = inspect.getdoc(fn)`, then `description, _, args_part = doc.partition(\"\\nArgs:\\n\")`. Argument lines look like `    query: Keywords.`; `re.findall(r\"^\\s+(\\w+):\\s*(.+)$\", args_part, re.MULTILINE)` gives `(name, text)` pairs, so `dict(...)` of it maps names to descriptions."
  - "Model: for each `name, param` in `inspect.signature(fn).parameters.items()`, add `fields[name] = (param.annotation, Field(default, description=...))`, where `default` is `...` (required) when `param.default is inspect.Parameter.empty`. Then `create_model(fn.__name__, __config__=ConfigDict(extra=\"forbid\"), **fields)`, and `model.model_json_schema()` is the schema. Remove `title`, `minimum` and `maximum` keys with a small recursive function over dicts and lists."
  - "In `run`: `valid = self.model.model_validate(args)` raises `ValidationError`; `e.errors()` is a list of dicts with `loc` (a tuple such as `(\"tags\", 0)`) and `msg`. Join each as `tags.0: <msg>` with `\"; \"`. Use `raise ToolError(...) from None` to drop pydantic's long chained traceback. On success, `self.fn(**valid.model_dump())`."
---
Writing a JSON schema by hand for every tool is slow, and it drifts away from the function it describes. Generate it from the function instead, and use the same information to **validate the model's input before the function runs**.

Edit **`toolkit.py`**: `Tool` (with `spec()`) and `ToolError` are given. Implement `tool(fn)` and `Tool.run(args)`. `tools.py` uses your decorator on lesson 2.1's three library tools; don't edit it.

### `tool(fn) -> Tool` (used as `@tool`)

- `name`: the function's name.
- `description`: the docstring (from `inspect.getdoc`) up to the line `Args:`, with surrounding whitespace stripped. A docstring without `Args:` is all description.
- Each parameter's description: its line under `Args:`, in the form `    name: text` (one line per parameter).
- `model`: a pydantic model built from the signature with `create_model`: each parameter's type hint, its default (no default means required), and its description. It must **reject unknown inputs** (`extra="forbid"`).
- `input_schema`: `model.model_json_schema()` with every `"title"`, `"minimum"` and `"maximum"` key removed, at any depth. Pydantic adds the titles; strict tool use rejects the ranges with a `400`, so `run` checks them instead. Pydantic already sets `"additionalProperties": false`.
- Raise `TypeError` when the function can't become a good tool, using these messages (with the function's name, for example `search`):
  - no docstring: `search needs a docstring: the model reads it as the description`;
  - a parameter without a type hint: `search: parameter 'limit' needs a type hint`;
  - a parameter not listed under `Args:`: `search: parameter 'limit' has no description under Args:`.

For example, this function:

```python
@tool
def search(query: str, limit: Annotated[int, Field(ge=1, le=10)] = 5) -> str:
    """Search the library.

    Args:
        query: Keywords.
        limit: Most results, 1 to 10.
    """
```

gives `name="search"`, `description="Search the library."` and this `input_schema`:

```python
{"type": "object", "additionalProperties": False, "required": ["query"],
 "properties": {"query": {"type": "string", "description": "Keywords."},
                "limit": {"type": "integer", "default": 5, "description": "Most results, 1 to 10."}}}
```

### `Tool.run(args) -> str`

- Validate `args` (the model's `tool_use` input, a dict) with `model`. If it's valid, call the function with the **validated** values (defaults filled in, `"2026-03-01"` converted to a `date`, and so on) and return the result as a string, for example `"5"` for `5`.
- If it's invalid, **don't call the function**. Raise `ToolError` with one entry per pydantic error, `<loc>: <msg>`, where `loc` parts are joined with `.` (for example `tags.0`), and entries are joined with `; `:

  ```
  Invalid input for search: limit: Input should be less than or equal to 10. Fix the input and call the tool again.
  Invalid input for search: query: Input should be a valid string; tags.0: Input should be a valid string. Fix the input and call the tool again.
  ```

  Where the parts come from: `model.model_validate(args)` raises `pydantic.ValidationError`, and its `e.errors()` method returns a list with one dict per problem. For `{"query": 5, "tags": [1]}` it returns:

  ```python
  [
      {'type': 'string_type', 'loc': ('query',), 'msg': 'Input should be a valid string', 'input': 5, 'url': '...'},
      {'type': 'string_type', 'loc': ('tags', 0), 'msg': 'Input should be a valid string', 'input': 1, 'url': '...'},
  ]
  ```

  You only need `loc` and `msg`. `loc` is a tuple that can contain ints (list indexes), so convert each part with `str` before joining: `('tags', 0)` becomes `tags.0`. Use `raise ToolError(...) from None`, so pydantic's long traceback isn't chained onto yours.
- A `ToolError` raised by the function itself passes through unchanged.

**Run** prints the specs your decorator generated, three bad inputs and their errors, then runs a real agent with the tools. **Check** tests the specs and the validation; no model calls.
