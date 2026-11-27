"""Ask three questions and show each answer with the passages it cites."""

import json
import os
from pathlib import Path

from anthropic import Anthropic
from chunks import Chunk, chunk_document
from corpus import load_corpus
from embed import local_embedder
from grounded import ask, cited_answer, to_search_results
from index import VectorIndex

K = 3  # passages per search

QUESTIONS = [
    "Why does a timestamp in the system prompt break prompt caching?",
    "How do I stop an agent from looping forever, and how do I see what it did?",
    "What is the capital of Australia?",  # not in the documents
]

client = Anthropic()
model = os.environ.get("AGENT_MODEL", "claude-haiku-5-5")
docs = load_corpus(Path(os.environ.get("CORPUS_DIR", "/corpus")))
chunks = [chunk for doc in docs for chunk in chunk_document(doc)]
print(f"Embedding {len(chunks)} chunks...")
index = VectorIndex(local_embedder())
index.add(chunks)


def search(query: str) -> list[Chunk]:
    print(f"  search_corpus: {query}")
    return [chunk for chunk, _ in index.search(query, K)]


blocks = to_search_results(search("prompt caching")[:1])
print(f"\nOne search result as the model gets it:\n{json.dumps(blocks, indent=2)}")

for question in QUESTIONS:
    print(f"\nQ: {question}")
    answer = cited_answer(ask(client, model, question, search))
    print(f"\n{answer.text}\n")
    for source in answer.sources:
        print(f"  {source[:100]}..." if len(source) > 100 else f"  {source}")
    print(f"  grounded: {'yes' if answer.grounded else 'NO (no citations: treat with care)'}")
