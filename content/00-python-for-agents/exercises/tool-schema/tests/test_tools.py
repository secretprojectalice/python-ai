import pytest
from pydantic import ValidationError

from tools import SearchArgs, parse_tool_input, search_tool_definition


def test_defaults() -> None:
    args = SearchArgs(query="agents")
    assert args.max_results == 5
    assert args.recency_days is None


@pytest.mark.parametrize(
    "kwargs",
    [
        {"query": ""},
        {"query": "x", "max_results": 0},
        {"query": "x", "max_results": 21},
        {"query": "x", "recency_days": 0},
    ],
)
def test_constraints_are_enforced(kwargs: dict) -> None:
    with pytest.raises(ValidationError):
        SearchArgs(**kwargs)


def test_every_field_is_described() -> None:
    properties = SearchArgs.model_json_schema()["properties"]
    assert set(properties) == {"query", "max_results", "recency_days"}
    for name, schema in properties.items():
        assert schema.get("description"), f"{name} has no description"


def test_tool_definition() -> None:
    tool = search_tool_definition()
    assert tool["name"] == "search_docs"
    assert isinstance(tool["description"], str) and tool["description"].strip()
    assert tool["input_schema"] == SearchArgs.model_json_schema()
    assert tool["input_schema"]["required"] == ["query"]


def test_parse_valid_input_converts_types() -> None:
    args = parse_tool_input('{"query": "agent memory", "max_results": "3"}')
    assert args == SearchArgs(query="agent memory", max_results=3)


def test_parse_names_every_bad_field() -> None:
    result = parse_tool_input('{"max_results": 50}')
    assert isinstance(result, str) and result.startswith("Invalid input:")
    assert "query" in result and "max_results" in result


def test_parse_never_raises_on_broken_json() -> None:
    result = parse_tool_input('{"query": "rag", ')
    assert isinstance(result, str) and result.startswith("Invalid input:")
