"""Run me: registers two tools, prints their definitions, then calls them like an agent would."""

import json

from tools import call, definitions, tool


@tool
def add(a: int, b: int) -> int:
    """Add two whole numbers.

    Use this for exact integer arithmetic.
    """
    return a + b


@tool
def repeat(text: str, times: int = 2, shout: bool = False) -> str:
    """Repeat a piece of text."""
    out = " ".join([text] * times)
    return out.upper() if shout else out


print("Definitions sent to the model:")
print(json.dumps(definitions(), indent=2))

print("\nCalls the model might make:")
for name, args in [
    ("add", {"a": 2, "b": 40}),
    ("repeat", {"text": "agent", "shout": True}),
    ("add", {"a": 1}),  # missing argument
    ("weather", {"city": "Kyiv"}),  # unknown tool
]:
    print(f"  {name}({args}) -> {call(name, args)!r}")

print("\nThe functions still work directly:", add(1, 2))
