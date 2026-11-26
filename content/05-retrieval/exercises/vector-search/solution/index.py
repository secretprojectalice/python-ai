"""An in-memory vector index over chunks, and a search tool for an agent."""

from chunks import Chunk
from embed import Embed, cosine
from tools import Tool

SEARCH_K = 3  # chunks the search tool returns
SEARCH_DESCRIPTION = (
    "Search the article collection by meaning. Returns the most relevant passages, each with "
    "an id in square brackets. Cite a passage by its id, for example [prompt-caching#2]."
)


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


def search_tool(index: VectorIndex) -> Tool:
    def search_corpus(query: str) -> str:
        results = index.search(query, SEARCH_K)
        if not results:
            return "No passages: the index is empty."
        return "\n\n".join(f"[{chunk.id}]\n{chunk.text}" for chunk, _ in results)

    return Tool(
        "search_corpus",
        SEARCH_DESCRIPTION,
        {"type": "object", "properties": {"query": {"type": "string"}}, "required": ["query"]},
        search_corpus,
        read_only=True,
    )
