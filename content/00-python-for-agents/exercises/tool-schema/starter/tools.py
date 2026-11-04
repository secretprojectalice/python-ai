"""The `search_docs` tool: its input model, its definition, and input validation."""

from pydantic import BaseModel, Field, ValidationError  # noqa: F401  (you'll need these)


class SearchArgs(BaseModel):
    """Arguments the model sends when it calls `search_docs`."""

    query: str
    # TODO: make `query` non-empty, and add `max_results` and `recency_days`.
    # TODO: give every field a description.


def search_tool_definition() -> dict:
    """The tool definition for the Anthropic Messages API."""
    # TODO: return {"name": ..., "description": ..., "input_schema": ...}
    raise NotImplementedError


def parse_tool_input(raw_json: str) -> SearchArgs | str:
    """Validate the model's tool input: SearchArgs if valid, else an error message."""
    # TODO: never raise; on failure return "Invalid input: ..." naming each bad field.
    raise NotImplementedError
