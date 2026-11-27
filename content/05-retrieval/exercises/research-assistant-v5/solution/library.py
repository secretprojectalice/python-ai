"""The library tool: hybrid search over the chunked corpus, with results the API can cite."""

from typing import Any

from bm25 import bm25_search
from grounded import to_search_results
from index import VectorIndex
from retrieval import fuse
from tools import Tool

SEARCH_K = 3  # passages the model gets per search
WIDE = 20  # candidates each search contributes to the fusion
SEARCH_DESCRIPTION = (
    "Search a library of articles about building AI agents, by meaning and by keywords. Returns "
    f"the {SEARCH_K} most relevant passages, which you can cite. Search again with other words "
    "if they don't answer the question."
)
SEARCH_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "query": {
            "type": "string",
            "description": "What to look for: a question, keywords or an exact name.",
        }
    },
    "required": ["query"],
}


# --- Yours ----------------------------------------------------------------------------------


def search_corpus_tool(index: VectorIndex) -> Tool:
    texts = {chunk.id: chunk.text for chunk in index.chunks}
    by_id = {chunk.id: chunk for chunk in index.chunks}

    def search_corpus(query: str) -> list[dict[str, Any]] | str:
        keyword = bm25_search(texts, query, WIDE)
        vector = [chunk.id for chunk, _ in index.search(query, WIDE)]
        best = fuse([keyword, vector])[:SEARCH_K]
        return to_search_results([by_id[id_] for id_ in best])

    return Tool("search_corpus", SEARCH_DESCRIPTION, SEARCH_SCHEMA, search_corpus, read_only=True)
