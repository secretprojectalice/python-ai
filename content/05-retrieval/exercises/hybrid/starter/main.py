"""Measure five ways to search the corpus on the same labelled questions."""

import os
from pathlib import Path

from anthropic import Anthropic
from bm25 import bm25_search
from chunks import chunk_document
from corpus import keyword_search, load_corpus
from embed import local_embedder
from index import VectorIndex
from retrieval import fuse, hit_rate, rerank

K = 3  # what the agent would get: the top 3 chunks
WIDE = 20  # how many candidates fusion and reranking start from

# A small labelled eval set: each question, and the document that answers it.
EVAL = [
    ("When should an agent ask a human before acting?", "human-in-the-loop"),
    ("My login stopped working after I forgot my credentials", "tool-errors"),
    ("get_weather_forecast", "tool-design"),
    ("find_customer", "tool-design"),
    ("YYYY-MM", "tool-design"),
    ("Why does a timestamp in the system prompt break the cache?", "prompt-caching"),
    ("How much overlap should neighbouring chunks have?", "chunking"),
    ("How do I stop an agent from looping forever?", "the-agent-loop"),
    ("A web page told my agent to email my files", "prompt-injection"),
    ("How can I see what my agent did step by step?", "observability-and-tracing"),
    ("Should one big agent do everything or several small ones?", "multi-agent-systems"),
    ("The model returned broken JSON", "structured-outputs"),
    ("My tool returned 50,000 lines of logs", "large-tool-results"),
    ("How do I check that my agent got better after a prompt change?", "agent-evals"),
]

client = Anthropic()
model = os.environ.get("AGENT_MODEL", "claude-haiku-5-5")
docs = load_corpus(Path(os.environ.get("CORPUS_DIR", "/corpus")))
chunks = [chunk for doc in docs for chunk in chunk_document(doc)]
texts = {c.id: c.text for c in chunks}
by_id = {c.id: c for c in chunks}
print(f"Embedding {len(chunks)} chunks...")
index = VectorIndex(local_embedder())
index.add(chunks)


def keyword(query: str) -> list[str]:
    return keyword_search(texts, query, WIDE)


def bm25(query: str) -> list[str]:
    return bm25_search(texts, query, WIDE)


def vector(query: str) -> list[str]:
    return [c.id for c, _ in index.search(query, WIDE)]


def hybrid(query: str) -> list[str]:
    return fuse([bm25(query), vector(query)])


def hybrid_reranked(query: str) -> list[str]:
    candidates = [by_id[i] for i in hybrid(query)[:WIDE]]
    return [c.id for c in rerank(client, model, query, candidates, keep=K)]


SEARCHES = {
    "keyword (5.1)": keyword,
    "BM25": bm25,
    "vector (5.2)": vector,
    "hybrid: BM25 + vector": hybrid,
    "hybrid + rerank": hybrid_reranked,
}
print(f"\nFound in the top {K}, out of {len(EVAL)} questions:")
misses: dict[str, list[str]] = {}
for name, search in SEARCHES.items():
    found = {question: search(question) for question, _ in EVAL}  # each search runs once
    rate = hit_rate(EVAL, found.__getitem__, K)
    print(f"  {name:<22} {round(rate * len(EVAL)):>2}  ({rate:.0%})")
    misses[name] = [q for q, doc in EVAL if hit_rate([(q, doc)], found.__getitem__, K) == 0]

for name in ("vector (5.2)", "hybrid: BM25 + vector", "hybrid + rerank"):
    print(f"\nMissed by {name}:")
    for question in misses[name] or ["(nothing)"]:
        print(f"  {question}")
