"""A tiny tool registry: decorate a function with @tool and it becomes a tool."""

import inspect  # noqa: F401  (you'll need it)
from collections.abc import Callable
from typing import Any

# name -> {"function": the function, "definition": its Anthropic tool definition}
TOOLS: dict[str, dict[str, Any]] = {}


def tool(fn: Callable[..., Any]) -> Callable[..., Any]:
    """Register `fn` as a tool and return it unchanged."""
    # TODO: build the definition from fn's name, docstring and signature; store it in TOOLS.
    # (No NotImplementedError here: a decorator runs at import time, so raising would stop
    # the tests from loading at all.)
    return fn


def definitions() -> list[dict[str, Any]]:
    """All registered tool definitions (what you send to the model)."""
    # TODO: return the "definition" of every registered tool.
    raise NotImplementedError


def call(name: str, args: dict[str, Any]) -> str:
    """Run a registered tool; always return a string, never raise."""
    # TODO: unknown tool -> "Error: unknown tool '<name>'"; tool raised -> "Error: <Type>: <msg>".
    raise NotImplementedError
