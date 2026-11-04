---
id: m0-tool-schema
lesson: m0-pydantic
title: Give a tool a schema
timeout_s: 30
hints:
  - "Constraints go into `Field(...)`: `Field(default=5, ge=1, le=20, description=...)`. An optional field is typed `int | None` with `default=None`."
  - "The schema is one call: `SearchArgs.model_json_schema()`. Put it under the `input_schema` key."
  - "In `parse_tool_input`, wrap `SearchArgs.model_validate_json(raw_json)` in `try` / `except ValidationError as e`, and build the message from `e.errors()`: each error has a `loc` (a tuple such as `('max_results',)`) and a `msg`."
---
Your agent will get a `search_docs` tool. Describe its input with Pydantic, turn that into a tool definition, and validate the JSON the model sends.

Edit **`tools.py`**:

1. **`SearchArgs`** fields:
   - `query`: required string, **not empty**
   - `max_results`: int, default `5`, between `1` and `20`
   - `recency_days`: optional int, at least `1`, default `None`
   - every field has a `description` (the model reads them)
2. **`search_tool_definition()`** returns a dict with `name` `"search_docs"`, a non-empty `description`, and `input_schema` set to the JSON Schema of `SearchArgs`.
3. **`parse_tool_input(raw_json)`** returns a `SearchArgs` for valid input. Otherwise it returns an error **string** that starts with `"Invalid input:"` and names every field with a problem. It must never raise, even on broken JSON.

Press **Run** to see your tool definition and how sample "model outputs" are parsed. Press **Check** to run the hidden tests.
