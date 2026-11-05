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
    messages: list[dict[str, Any]] = [{"role": "user", "content": f"{INSTRUCTIONS}\n\n{text}"}]
    for attempt in (1, 2):
        response = client.messages.create(
            model=model,
            max_tokens=max_tokens,
            output_config={"format": {"type": "json_schema", "schema": SCHEMA}},
            messages=messages,  # type: ignore[arg-type]
        )
        if response.stop_reason in ("max_tokens", "refusal"):
            raise ExtractionError(f"no usable output: stop_reason={response.stop_reason}")
        raw = "".join(block.text for block in response.content if block.type == "text")
        try:
            return Paper.model_validate_json(raw)
        except ValidationError as e:
            if attempt == 2:
                raise ExtractionError(f"still invalid after a retry: {e}") from e
            messages += [
                {"role": "assistant", "content": raw},
                {"role": "user", "content": f"That JSON failed validation:\n{e}\nReturn corrected JSON."},
            ]
    raise AssertionError("unreachable")
