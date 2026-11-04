"""The `search_docs` tool: its input model, its definition, and input validation."""

from pydantic import BaseModel, Field, ValidationError


class SearchArgs(BaseModel):
    """Arguments the model sends when it calls `search_docs`."""

    query: str = Field(
        min_length=1,
        description="What to search for, in plain words, e.g. 'agent memory patterns'.",
    )
    max_results: int = Field(
        default=5, ge=1, le=20, description="How many results to return (1-20)."
    )
    recency_days: int | None = Field(
        default=None,
        ge=1,
        description="Only return documents from the last N days. Omit for any age.",
    )


def search_tool_definition() -> dict:
    """The tool definition for the Anthropic Messages API."""
    return {
        "name": "search_docs",
        "description": "Search the course's document collection and return matching passages.",
        "input_schema": SearchArgs.model_json_schema(),
    }


def parse_tool_input(raw_json: str) -> SearchArgs | str:
    """Validate the model's tool input: SearchArgs if valid, else an error message."""
    try:
        return SearchArgs.model_validate_json(raw_json)
    except ValidationError as e:
        problems = "; ".join(
            f"{'.'.join(map(str, err['loc'])) or 'input'}: {err['msg']}" for err in e.errors()
        )
        return f"Invalid input: {problems}"
