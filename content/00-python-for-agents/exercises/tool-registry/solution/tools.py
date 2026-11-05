"""A tiny tool registry: decorate a function with @tool and it becomes a tool."""

import inspect
from collections.abc import Callable
from typing import Any

# name -> {"function": the function, "definition": its Anthropic tool definition}
TOOLS: dict[str, dict[str, Any]] = {}

JSON_TYPES: dict[type, str] = {str: "string", int: "integer", float: "number", bool: "boolean"}


def tool(fn: Callable[..., Any]) -> Callable[..., Any]:
    """Register `fn` as a tool and return it unchanged."""
    properties: dict[str, dict[str, str]] = {}
    required: list[str] = []
    for name, param in inspect.signature(fn).parameters.items():
        json_type = JSON_TYPES.get(param.annotation)
        if json_type is None:
            raise TypeError(f"{fn.__name__}: unsupported type for parameter {name!r}")
        properties[name] = {"type": json_type}
        if param.default is inspect.Parameter.empty:
            required.append(name)

    doc = inspect.getdoc(fn) or ""
    TOOLS[fn.__name__] = {
        "function": fn,
        "definition": {
            "name": fn.__name__,
            "description": doc.splitlines()[0] if doc else "",
            "input_schema": {"type": "object", "properties": properties, "required": required},
        },
    }
    return fn


def definitions() -> list[dict[str, Any]]:
    """All registered tool definitions (what you send to the model)."""
    return [entry["definition"] for entry in TOOLS.values()]


def call(name: str, args: dict[str, Any]) -> str:
    """Run a registered tool; always return a string, never raise."""
    if name not in TOOLS:
        return f"Error: unknown tool '{name}'"
    try:
        return str(TOOLS[name]["function"](**args))
    except Exception as e:
        return f"Error: {type(e).__name__}: {e}"
