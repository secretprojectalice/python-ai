"""Search the corpus by meaning, next to lesson 5.1's keyword search."""

import os
import time
from pathlib import Path

from chunks import chunk_document
from corpus import keyword_search, load_corpus
from embed import local_embedder, mmr
from index import VectorIndex, search_tool
from tools import call_tool

QUESTIONS = [
    "When should an agent ask a human before acting?",  # lesson 5.1's keyword miss
    "My login stopped working after I forgot my credentials",  # no words in common
    "get_weather_forecast",  # an exact tool name
]

docs = load_corpus(Path(os.environ.get("CORPUS_DIR", "/corpus")))
chunks = [chunk for doc in docs for chunk in chunk_document(doc)]
start = time.monotonic()
index = VectorIndex(local_embedder())
index.add(chunks)
print(f"Embedded {len(index.chunks)} chunks in {time.monotonic() - start:.1f} s")
print(f"Each vector has {len(index.vectors[0])} numbers\n")

texts = {c.id: c.text for c in chunks}
for question in QUESTIONS:
    print(f"Q: {question}")
    print(f"  keyword: {', '.join(keyword_search(texts, question, 3)) or '(nothing)'}")
    found = index.search(question, 3)
    print(f"  vector:  {', '.join(f'{c.id} ({score:.2f})' for c, score in found)}\n")

question = "What is prompt caching?"
vectors = dict(zip([c.id for c in index.chunks], index.vectors, strict=True))
candidates = index.search(question, 20)
print(f"MMR, Q: {question}")
print(f"  plain:     {', '.join(c.id for c, _ in candidates[:5])}")
for lam in (0.8, 0.5):
    picked = mmr(candidates, vectors, 5, lam)
    print(f"  lam = {lam}: {', '.join(c.id for c, _ in picked)}")
print("  All five prompt-caching chunks are the right answer here: MMR only helps when the top")
print("  results repeat each other.\n")

tools = {"search_corpus": search_tool(index)}
content, _ = call_tool(tools, "search_corpus", {"query": "Why does a timestamp break the cache?"})
print(f"What the model sees from search_corpus:\n{content}")
