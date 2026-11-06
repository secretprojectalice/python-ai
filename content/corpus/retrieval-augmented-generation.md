---
title: Retrieval-augmented generation
tags: [rag, retrieval, search]
---
Retrieval-augmented generation (RAG) answers questions from a collection of documents the model was never trained on. Instead of hoping the model knows the answer, the system finds relevant passages and puts them into the prompt.

## The basic pipeline

1. **Ingest:** split each document into chunks and index them, for example by computing an embedding for each chunk.
2. **Retrieve:** for a question, find the chunks most likely to contain the answer.
3. **Generate:** send the question plus the retrieved chunks to the model, and ask it to answer from them and cite them.

## Classic RAG versus agentic retrieval

In classic RAG, retrieval happens once, before the model is called. In agentic retrieval, search is a tool: the model decides what to search for, reads the results, and searches again with a better query if the first attempt missed. Agentic retrieval handles multi-part questions better; classic RAG is cheaper and more predictable.

## Combining search methods

Keyword search (such as BM25) is good at exact terms, names and codes. Embedding search is good at meaning and paraphrase. Many systems run both and merge the results, sometimes followed by a reranking step that orders the candidates more precisely.

## Grounding the answer

Ask the model to answer only from the provided passages and to say when they do not contain the answer. Citations that point to specific chunks let both users and evaluations check that the answer is really supported.
