import pytest

from tools import TOOLS, call, definitions, tool


@tool
def multiply(x: float, y: float) -> float:
    """Multiply two numbers.

    Second paragraph that must not end up in the description.
    """
    return x * y


@tool
def lookup(key: str, exact: bool = True, limit: int = 3) -> str:
    """Look a key up."""
    if key == "boom":
        raise ValueError("lookup failed")
    return f"{key}:{exact}:{limit}"


def test_decorator_returns_the_function_unchanged() -> None:
    assert multiply(2, 3) == 6
    assert multiply.__name__ == "multiply"
    assert TOOLS["multiply"]["function"] is multiply


def _without_matching_defaults(properties: dict, defaults: dict) -> dict:
    """A `default` in the schema is optional, but if present it must be the real default."""
    result = {}
    for name, schema in properties.items():
        schema = dict(schema)
        if "default" in schema:
            assert schema.pop("default") == defaults.get(name), f"wrong default for {name}"
        result[name] = schema
    return result


def test_definition_from_signature_and_docstring() -> None:
    definition = TOOLS["lookup"]["definition"]
    assert definition["name"] == "lookup"
    assert definition["description"] == "Look a key up."
    schema = definition["input_schema"]
    assert schema["type"] == "object"
    assert schema["required"] == ["key"]
    assert _without_matching_defaults(schema["properties"], {"exact": True, "limit": 3}) == {
        "key": {"type": "string"},
        "exact": {"type": "boolean"},
        "limit": {"type": "integer"},
    }


def test_description_is_the_first_docstring_line() -> None:
    assert TOOLS["multiply"]["definition"]["description"] == "Multiply two numbers."
    assert TOOLS["multiply"]["definition"]["input_schema"]["properties"]["x"]["type"] == "number"


def test_unsupported_types_fail_at_decoration_time() -> None:
    with pytest.raises(TypeError):

        @tool
        def bad(items: list) -> int:
            """Count items."""
            return len(items)

    assert "bad" not in TOOLS


def test_definitions_lists_all_registered_tools() -> None:
    names = {d["name"] for d in definitions()}
    assert {"multiply", "lookup"} <= names


def test_call_returns_strings() -> None:
    assert call("multiply", {"x": 2, "y": 2.5}) == "5.0"
    assert call("lookup", {"key": "a", "limit": 1}) == "a:True:1"


def test_call_never_raises() -> None:
    assert call("nope", {}) == "Error: unknown tool 'nope'"
    assert call("lookup", {"key": "boom"}) == "Error: ValueError: lookup failed"
    assert call("multiply", {"x": 1}).startswith("Error: TypeError:")
