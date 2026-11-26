"""Compare what keyword search would send to the model: whole documents, then chunks."""

import os
from pathlib import Path

from chunks import chunk_document
from corpus import keyword_search, load_corpus, words

QUESTIONS = [
    "Why does a timestamp in the system prompt break the cache?",
    "How much overlap should neighbouring chunks have?",
    "When should an agent ask a human before acting?",
]

docs = load_corpus(Path(os.environ.get("CORPUS_DIR", "/corpus")))
chunks = [chunk for doc in docs for chunk in chunk_document(doc)]
average = sum(words(c.text) for c in chunks) // len(chunks)
print(f"{len(docs)} documents -> {len(chunks)} chunks, {average} words each on average\n")
example = next(c for c in chunks if c.id == "prompt-caching#2")
print(f"One chunk, {example.id}:\n{example.text}\n")

doc_texts = {d.id: f"{d.title}\n{d.text}" for d in docs}
chunk_texts = {c.id: c.text for c in chunks}
by_id = {c.id: c for c in chunks}
for question in QUESTIONS:
    print(f"Q: {question}")
    top_docs = keyword_search(doc_texts, question, 3)
    sent = sum(words(doc_texts[i]) for i in top_docs)
    print(f"  whole documents: {', '.join(top_docs)}  ->  {sent} words to the model")
    top_chunks = keyword_search(chunk_texts, question, 3)
    sent = sum(words(chunk_texts[i]) for i in top_chunks)
    print(f"  chunks:          {', '.join(top_chunks)}  ->  {sent} words to the model")
    print(f"  best chunk: {by_id[top_chunks[0]].heading}" if top_chunks else "  no chunk")
    print()

print("Question 3: the whole documents found human-in-the-loop first, but the best chunk is off.")
print("A short chunk has few words to match, and keywords miss synonyms (ask a human, approval).")
print("Lesson 5.2 searches by meaning instead.")
