"""An in-memory vector index over chunks.

Given: lesson 5.2's reference solution, without the search tool. You don't need to edit this file.
"""

from chunks import Chunk
from embed import Embed, cosine


class VectorIndex:
    def __init__(self, embed: Embed) -> None:
        self.embed = embed
        self.chunks: list[Chunk] = []
        self.vectors: list[list[float]] = []  # self.vectors[i] is the vector of self.chunks[i]

    def add(self, chunks: list[Chunk]) -> None:
        if not chunks:
            return
        vectors = self.embed([c.text for c in chunks], "passage")
        self.chunks.extend(chunks)
        self.vectors.extend(vectors)

    def search(self, query: str, k: int) -> list[tuple[Chunk, float]]:
        if not self.chunks:
            return []
        [query_vector] = self.embed([query], "query")
        pairs = zip(self.chunks, self.vectors, strict=True)
        scored = [(chunk, cosine(query_vector, vector)) for chunk, vector in pairs]
        scored.sort(key=lambda pair: (-pair[1], pair[0].id))
        return scored[:k]
