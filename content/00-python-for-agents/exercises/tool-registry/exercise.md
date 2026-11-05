---
id: m0-tool-registry
lesson: m0-decorators
title: Build a @tool registry
timeout_s: 30
hints:
  - "`@tool` is a plain decorator: `def tool(fn): ...; TOOLS[fn.__name__] = {...}; return fn`. It returns the function unchanged, so the function still works normally."
  - "Loop over `inspect.signature(fn).parameters.items()`. Look each `param.annotation` up in a dict such as `{str: \"string\", int: \"integer\", float: \"number\", bool: \"boolean\"}`, and raise `TypeError` when it's missing. A parameter is required when `param.default is inspect.Parameter.empty`."
  - "In `call`, check the name first, then wrap `fn(**args)` in `try` / `except Exception as e` and return `f\"Error: {type(e).__name__}: {e}\"`."
---
Turn plain functions into tools, the way agent frameworks do.

Edit **`tools.py`**:

1. **`@tool`** registers the decorated function in `TOOLS` under its function name, and returns the function **unchanged** (it must still be callable as usual). The registered entry has:
   - `"function"`: the function itself
   - `"definition"`: an Anthropic tool definition:
     - `name`: the function name
     - `description`: the **first line** of its docstring
     - `input_schema`: `{"type": "object", "properties": {...}, "required": [...]}`, where each parameter maps to `{"type": ...}` (`str` → `"string"`, `int` → `"integer"`, `float` → `"number"`, `bool` → `"boolean"`), optionally with its `"default"`, and parameters without a default are required
   - A parameter with any other type hint raises **`TypeError`** at decoration time. Failing early beats confusing the model later.
2. **`definitions()`** returns the list of all registered tool definitions.
3. **`call(name, args)`** runs the tool with keyword arguments and returns the result **as a string**. It never raises: for an unknown tool, return `"Error: unknown tool '<name>'"`; if the tool raises, return `"Error: <ExceptionType>: <message>"`.

**Run** registers two sample tools from `main.py` and shows their definitions and calls. **Check** runs the hidden tests.
