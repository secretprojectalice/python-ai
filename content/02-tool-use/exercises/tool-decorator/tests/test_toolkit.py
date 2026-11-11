from datetime import date
from typing import Annotated, Any, Literal

import pytest
from pydantic import Field
from toolkit import Tool, ToolError, tool

CALLS: list[dict[str, Any]] = []


def make_search() -> Tool:
    @tool
    def search_papers(
        query: str,
        tags: list[str],
        limit: Annotated[int, Field(ge=1, le=10)] = 5,
        sort: Literal["newest", "oldest"] = "newest",
        since: date | None = None,
    ) -> str:
        """Search the paper library by keywords.

        Use this when you need papers on a topic.

        Args:
            query: Keywords, for example 'agent memory'.
            tags: Only papers with all of these tags.
            limit: Most results to return, 1 to 10.
            sort: Order of the results.
            since: Only papers added on or after this date, for example 2026-03-01.
        """
        CALLS.append(
            {"query": query, "tags": tags, "limit": limit, "sort": sort, "since": since}
        )
        return f"{len(CALLS)} searches so far"

    return search_papers


@pytest.fixture(autouse=True)
def _reset_calls() -> None:
    CALLS.clear()


# --- Building the spec ----------------------------------------------------------------------


def test_name_and_description_come_from_the_function() -> None:
    t = make_search()
    assert t.name == "search_papers"
    assert t.description == (
        "Search the paper library by keywords.\n\nUse this when you need papers on a topic."
    )


def test_input_schema_comes_from_the_type_hints_and_args() -> None:
    assert make_search().input_schema == {
        "type": "object",
        "properties": {
            "query": {"type": "string", "description": "Keywords, for example 'agent memory'."},
            "tags": {
                "type": "array",
                "items": {"type": "string"},
                "description": "Only papers with all of these tags.",
            },
            "limit": {
                "type": "integer",
                "default": 5,
                "description": "Most results to return, 1 to 10.",
            },
            "sort": {
                "type": "string",
                "enum": ["newest", "oldest"],
                "default": "newest",
                "description": "Order of the results.",
            },
            "since": {
                "anyOf": [{"type": "string", "format": "date"}, {"type": "null"}],
                "default": None,
                "description": "Only papers added on or after this date, for example 2026-03-01.",
            },
        },
        "required": ["query", "tags"],
        "additionalProperties": False,
    }


def test_spec_is_ready_for_strict_tool_use() -> None:
    spec = make_search().spec()
    assert spec["strict"] is True
    assert spec["input_schema"]["additionalProperties"] is False
    text = str(spec)
    assert "title" not in text, "pydantic's titles must be removed"
    assert "minimum" not in text and "maximum" not in text, "strict tool use rejects ranges"


def test_a_function_without_parameters() -> None:
    @tool
    def list_tags() -> str:
        """List every tag used in the library."""
        return "agents, rag"

    assert list_tags.description == "List every tag used in the library."
    assert list_tags.input_schema == {
        "type": "object",
        "properties": {},
        "additionalProperties": False,
    }
    assert list_tags.run({}) == "agents, rag"


def test_missing_docstring_is_rejected() -> None:
    with pytest.raises(TypeError, match="search needs a docstring"):

        @tool
        def search(query: str) -> str:
            return query


def test_missing_type_hint_is_rejected() -> None:
    with pytest.raises(TypeError, match="search: parameter 'limit' needs a type hint"):

        @tool
        def search(query: str, limit=5) -> str:  # type: ignore[no-untyped-def]
            """Search.

            Args:
                query: Keywords.
                limit: Most results.
            """
            return query


def test_undocumented_parameter_is_rejected() -> None:
    with pytest.raises(TypeError, match="search: parameter 'limit' has no description under Args:"):

        @tool
        def search(query: str, limit: int = 5) -> str:
            """Search.

            Args:
                query: Keywords.
            """
            return query


# --- Running with validation ----------------------------------------------------------------


def test_run_validates_fills_defaults_and_converts() -> None:
    result = make_search().run({"query": "memory", "tags": ["agents"], "since": "2026-03-01"})
    assert result == "1 searches so far"
    assert CALLS == [
        {
            "query": "memory",
            "tags": ["agents"],
            "limit": 5,
            "sort": "newest",
            "since": date(2026, 3, 1),  # a date object, not the string
        }
    ]


def test_run_returns_a_string() -> None:
    @tool
    def add(a: int, b: int) -> int:
        """Add two numbers.

        Args:
            a: First number.
            b: Second number.
        """
        return a + b

    assert add.run({"a": 2, "b": 3}) == "5"


@pytest.mark.parametrize(
    ("args", "problems"),
    [
        ({"tags": []}, "query: Field required"),
        (
            {"query": "x", "tags": [], "limit": 50},
            "limit: Input should be less than or equal to 10",
        ),
        (
            {"query": "x", "tags": [], "sort": "best"},
            "sort: Input should be 'newest' or 'oldest'",
        ),
        ({"query": "x", "tags": [], "colour": "red"}, "colour: Extra inputs are not permitted"),
        (
            {"query": "x", "tags": "agents"},
            "tags: Input should be a valid list",
        ),
        (
            {"query": 3, "tags": [1]},
            "query: Input should be a valid string; tags.0: Input should be a valid string",
        ),
    ],
)
def test_invalid_input_becomes_a_tool_error(args: dict[str, Any], problems: str) -> None:
    with pytest.raises(ToolError) as e:
        make_search().run(args)
    assert str(e.value) == (
        f"Invalid input for search_papers: {problems}. Fix the input and call the tool again."
    )
    assert CALLS == [], "the function must not run on invalid input"


def test_tool_errors_from_the_function_pass_through() -> None:
    @tool
    def get_paper(paper_id: str) -> str:
        """Get a paper.

        Args:
            paper_id: A paper id.
        """
        raise ToolError(f"No paper with id '{paper_id}'.")

    with pytest.raises(ToolError, match="^No paper with id 'x'.$"):
        get_paper.run({"paper_id": "x"})
