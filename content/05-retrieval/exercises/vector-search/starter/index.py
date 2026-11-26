"""An in-memory vector index over chunks, and a search tool for an agent."""

from chunks import Chunk
from embed import Embed, cosine  # noqa: F401 (you'll use cosine)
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
        # TODO: embed the texts of all the chunks in ONE call with kind "passage", then append
        # the chunks to self.chunks and their vectors to self.vectors, in the same order.
        raise NotImplementedError

    def search(self, query: str, k: int) -> list[tuple[Chunk, float]]:
        # TODO: the k chunks most similar to the query, as (chunk, score) pairs, best first.
        # See exercise.md for the exact rules (kind "query", ties, an empty index).
        raise NotImplementedError


def search_tool(index: VectorIndex) -> Tool:
    # TODO: a read-only Tool named "search_corpus" with SEARCH_DESCRIPTION and one required
    # string input, "query"; it returns the top SEARCH_K chunks in the format in exercise.md.
    raise NotImplementedError
