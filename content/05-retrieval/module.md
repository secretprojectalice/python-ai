---
id: m5
order: 5
title: Retrieval (RAG)
summary: Find the right passages in a document collection and ground answers in them. Chunking, embeddings and vector search, hybrid search and reranking, and citations the API ties to your sources. Ends with version 5 of your Research Assistant, which retrieves from the corpus and cites what it used.
---
An agent can only answer from what reaches its context. Module 2 searched the corpus by counting keyword matches and read whole documents. This module builds real retrieval: split documents into chunks, find chunks by meaning with embeddings, combine that with keyword search, and let the API tie every claim in the answer to the passage it came from.
