"""The library tool: hybrid search over the chunked corpus, with results the API can cite."""

from typing import Any

from bm25 import bm25_search  # noqa: F401 (you'll use it)
from grounded import to_search_results  # noqa: F401 (you'll use it)
from index import VectorIndex
from retrieval import fuse  # noqa: F401 (you'll use it)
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
    # TODO: a read-only Tool named "search_corpus" whose function fuses a BM25 ranking and a
    # vector ranking of index.chunks and returns the top SEARCH_K as search_result blocks.
    # See exercise.md.
    raise NotImplementedError
