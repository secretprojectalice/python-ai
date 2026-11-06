---
title: Embeddings and semantic search
tags: [rag, retrieval, embeddings]
---
An embedding is a list of numbers, a vector, that represents the meaning of a piece of text. Texts with similar meanings get vectors that point in similar directions, even when they share no words. "How do I reset my password?" and "I forgot my login credentials" end up close together.

## Semantic search

To search by meaning, embed every chunk of your documents once and store the vectors. At query time, embed the question and find the stored vectors closest to it, usually by cosine similarity. The closest chunks are the most likely to be relevant.

## Vector stores

For a few thousand chunks, a plain array and a brute-force comparison are fast enough. Larger collections use a vector database or an index that finds approximate nearest neighbours quickly. Most vector stores also keep metadata with each vector, so you can filter by source, date or permission before ranking.

## Limitations

Embeddings capture general meaning but are weak at exact matches: part numbers, rare names, error codes. They also depend on the model that produced them, so vectors from different embedding models cannot be compared, and changing the model means re-embedding everything.

## Hybrid search

Combining embedding search with keyword search covers both weaknesses. A simple approach runs both searches and merges the ranked lists, for example with reciprocal rank fusion, which rewards documents that rank well in either list.
