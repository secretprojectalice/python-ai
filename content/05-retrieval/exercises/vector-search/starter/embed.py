"""Embedding functions and vector math.

Given. You don't need to edit this file.

An embed function takes a list of texts and a kind, and returns one vector per text, in order:

    embed(["Prompt caching reuses a prefix.", "Chunks follow headings."], "passage")
    -> [[0.012, -0.087, ...], [0.044, 0.019, ...]]      # 384 numbers each with the local model

kind is "passage" for texts you store and "query" for questions: retrieval models embed the two
slightly differently.
"""

import math
from collections.abc import Callable
from typing import Literal

from chunks import Chunk

Kind = Literal["query", "passage"]
Embed = Callable[[list[str], Kind], list[list[float]]]

LOCAL_MODEL = "BAAI/bge-small-en-v1.5"  # baked into the sandbox image


def local_embedder(model: str = LOCAL_MODEL) -> Embed:
    """An embed function backed by fastembed, running on your machine: no key, no network.

    A hosted API looks the same. With Voyage AI (which Anthropic's docs point to):

        vo = voyageai.Client()
        vo.embed(texts, model="voyage-4-lite", input_type="document" or "query").embeddings
    """
    from fastembed import TextEmbedding  # imported here, so tests don't load the model

    engine = TextEmbedding(model, threads=1)  # the sandbox has one CPU: more threads only fight

    def embed(texts: list[str], kind: Kind) -> list[list[float]]:
        if kind == "query":
            vectors = engine.query_embed(texts)
        else:  # small batches: each batch is padded to its longest text
            vectors = engine.passage_embed(texts, batch_size=16)
        return [v.tolist() for v in vectors]

    return embed


def cosine(a: list[float], b: list[float]) -> float:
    """Cosine similarity: 1.0 = same direction, 0.0 = unrelated. 0.0 if either vector is zero.

    >>> cosine([1.0, 0.0], [2.0, 0.0])
    1.0
    >>> cosine([1.0, 0.0], [0.0, 3.0])
    0.0
    """
    norms = math.sqrt(sum(x * x for x in a)) * math.sqrt(sum(y * y for y in b))
    if norms == 0:
        return 0.0
    return sum(x * y for x, y in zip(a, b, strict=True)) / norms


def mmr(
    results: list[tuple[Chunk, float]], vectors: dict[str, list[float]], k: int, lam: float
) -> list[tuple[Chunk, float]]:
    """Maximal Marginal Relevance: pick k of the results, trading relevance for variety.

    results are (chunk, score) pairs from a search, best first; vectors maps chunk ids to their
    vectors. Each pick maximizes  lam * score - (1 - lam) * (highest cosine to a chunk already
    picked). lam = 1.0 is the plain ranking; lower values prefer chunks unlike the ones picked.
    """
    picked: list[tuple[Chunk, float]] = []
    left = list(results)
    while left and len(picked) < k:

        def value(item: tuple[Chunk, float]) -> float:
            chunk, score = item
            similar = max((cosine(vectors[chunk.id], vectors[p.id]) for p, _ in picked), default=0)
            return lam * score - (1 - lam) * similar

        best = max(left, key=value)
        picked.append(best)
        left.remove(best)
    return picked
