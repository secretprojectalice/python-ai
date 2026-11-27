"""Measure retrieval, merge rankings, and rerank with a model."""

from collections.abc import Callable
from typing import Any

from anthropic import Anthropic
from chunks import Chunk
from pydantic import BaseModel, ValidationError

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
    if not eval_set:
        return 0.0
    hits = 0
    for question, doc_id in eval_set:
        found = {chunk_id.split("#")[0] for chunk_id in search(question)[:k]}
        hits += doc_id in found
    return hits / len(eval_set)


def fuse(rankings: list[list[str]], k: int = 60) -> list[str]:
    scores: dict[str, float] = {}
    for ranking in rankings:
        for rank, id_ in enumerate(ranking, start=1):
            scores[id_] = scores.get(id_, 0.0) + 1 / (k + rank)
    return sorted(scores, key=lambda id_: (-scores[id_], id_))


def rerank(
    client: Anthropic, model: str, query: str, chunks: list[Chunk], keep: int
) -> list[Chunk]:
    if not chunks:
        return []
    response = client.messages.create(
        model=model,
        max_tokens=RERANK_MAX_TOKENS,
        system=RERANK_PROMPT,
        output_config={"format": {"type": "json_schema", "schema": SCHEMA}},
        messages=[{"role": "user", "content": rerank_message(query, chunks)}],
    )
    if response.stop_reason in ("max_tokens", "refusal"):
        return chunks[:keep]
    raw = "".join(block.text for block in response.content if block.type == "text")
    try:
        ids = Ranking.model_validate_json(raw).ids
    except ValidationError:
        return chunks[:keep]
    by_id = {c.id: c for c in chunks}
    ordered: list[Chunk] = []
    for id_ in ids:
        if id_ in by_id and by_id[id_] not in ordered:
            ordered.append(by_id[id_])
    ordered += [c for c in chunks if c not in ordered]
    return ordered[:keep]
