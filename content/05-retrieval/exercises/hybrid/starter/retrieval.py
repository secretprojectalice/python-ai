"""Measure retrieval, merge rankings, and rerank with a model."""

from collections.abc import Callable
from typing import Any

from anthropic import Anthropic
from chunks import Chunk
from pydantic import BaseModel, ValidationError  # noqa: F401 (you'll use both)

Search = Callable[[str], list[str]]  # a query in, chunk ids out, best first

# --- Given: the rerank request --------------------------------------------------------------

RERANK_PROMPT = (
    "You rank passages for a search engine. You get a question and numbered passages, each "
    "with an id in square brackets. Return the ids of all the passages, the most useful for "
    "answering the question first."
)
RERANK_MAX_TOKENS = 500
SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {"ids": {"type": "array", "items": {"type": "string"}}},
    "required": ["ids"],
    "additionalProperties": False,
}


class Ranking(BaseModel):
    ids: list[str]


def rerank_message(query: str, chunks: list[Chunk]) -> str:
    """The user message: the question, then each passage as "[id]" and its text.

    >>> print(rerank_message("Why?", [Chunk("a#0", "a", "A", "H", "A > H\\n\\nBecause.")]))
    Question: Why?
    <BLANKLINE>
    Passages:
    <BLANKLINE>
    [a#0]
    A > H
    <BLANKLINE>
    Because.
    """
    passages = "\n\n".join(f"[{c.id}]\n{c.text}" for c in chunks)
    return f"Question: {query}\n\nPassages:\n\n{passages}"


# --- Yours ----------------------------------------------------------------------------------


def hit_rate(eval_set: list[tuple[str, str]], search: Search, k: int) -> float:
    # TODO: the share of (question, doc_id) pairs whose doc_id is among the documents of the
    # first k chunk ids that search(question) returns. 0.0 for an empty eval_set.
    raise NotImplementedError


def fuse(rankings: list[list[str]], k: int = 60) -> list[str]:
    # TODO: reciprocal rank fusion: every id gets 1 / (k + rank) from each ranking it is in
    # (rank 1 = first); return all ids, highest total first, ties in order of id.
    raise NotImplementedError


def rerank(
    client: Anthropic, model: str, query: str, chunks: list[Chunk], keep: int
) -> list[Chunk]:
    # TODO: one structured-output call that orders the chunks; the first `keep` of them.
    # See exercise.md for the request and for what to do with a sloppy or failed answer.
    raise NotImplementedError
