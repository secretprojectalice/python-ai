"""Turn a paper description into a validated record, letting the model fix its own mistakes."""

from typing import Any

from anthropic import Anthropic
from pydantic import BaseModel, Field, ValidationError  # noqa: F401  (you'll need ValidationError)


class Paper(BaseModel):
    title: str
    authors: list[str]
    year: int = Field(ge=1950, le=2026)  # a schema can't enforce this range; Pydantic does
    topics: list[str]


# What structured outputs enforce: valid JSON, these types, all fields present.
SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "title": {"type": "string"},
        "authors": {"type": "array", "items": {"type": "string"}},
        "year": {"type": "integer"},
        "topics": {"type": "array", "items": {"type": "string"}},
    },
    "required": ["title", "authors", "year", "topics"],
    "additionalProperties": False,
}

INSTRUCTIONS = "Extract the paper's title, authors, publication year and 2-4 topics from this text:"


class ExtractionError(Exception):
    """The model's output could not be turned into a valid Paper."""


def extract_paper(client: Anthropic, text: str, *, model: str, max_tokens: int = 1000) -> Paper:
    """Ask for JSON matching SCHEMA, validate it as a Paper, and retry once with the error."""
    # TODO: send f"{INSTRUCTIONS}\n\n{text}" with output_config set to SCHEMA. Raise
    #       ExtractionError on a "max_tokens" or "refusal" stop reason. Validate the JSON;
    #       if it fails, send it back with the error and ask again, once (see the task).
    raise NotImplementedError
