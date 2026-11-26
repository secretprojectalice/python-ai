---
id: m5-vector-search
title: Embeddings and vector search
minutes: 20
---
# Embeddings and vector search

> **Why this matters for agents:** keyword search finds the words you typed. Users and models rarely use the words the document uses: "ask a human before acting" vs "approval", "forgot my credentials" vs "login error". Embeddings let an agent search by meaning, and a vector index is much simpler than its reputation: embed, store, compare.

## What an embedding is

An **embedding model** turns a text into a vector: a fixed-length list of numbers (384 for the model in your sandbox, 1,024 or more for large hosted models). The model is trained so that texts with similar meaning get vectors that point in similar directions, even when they share no words.

You compare two vectors with **cosine similarity**: the cosine of the angle between them.

```
cosine(a, b) = (a . b) / (|a| * |b|)        1.0 same direction, 0.0 unrelated
```

Many models return vectors of length 1 (normalized), and then cosine is just the dot product. That's why vector databases often offer "dot product" as the fast option.

## Query and passage embeddings

A question and the passage that answers it don't look alike: one is short and asks, the other is long and states. Retrieval models are trained for this asymmetry and embed the two kinds slightly differently. The API makes you say which one you're embedding:

| Provider | Stored texts | Questions |
|---|---|---|
| fastembed (local, your sandbox) | `passage_embed(texts)` | `query_embed(texts)` |
| Voyage AI (hosted) | `input_type="document"` | `input_type="query"` |

Anthropic doesn't offer an embedding model; its docs point to Voyage AI. A hosted call looks like this, and swapping it for the local model changes only the embed function:

```python
vo = voyageai.Client()
vectors = vo.embed(texts, model="voyage-4-lite", input_type="document").embeddings
```

**One model for both sides.** Vectors from different models live in different spaces and can't be compared. Changing the embedding model means re-embedding every stored chunk.

## A vector index is a list and a loop

To search by meaning: embed every chunk once (as passages) and keep the vectors. For each query, embed it (as a query), compute its similarity to every stored vector, and return the closest chunks.

That brute-force loop is fine for thousands of chunks: here, 129 vectors take a millisecond to compare. A **vector database** (pgvector, Qdrant, Pinecone and others) earns its place when you have millions of vectors (it uses approximate nearest-neighbour indexes that skip most comparisons), need to filter by metadata (source, date, permissions) before ranking, or need many processes to share one index.

**Batch the embedding calls.** Embedding is the slow, paid part. Send many texts per call: one call per chunk multiplies the overhead and, with a hosted API, the requests.

## Scores rank; they don't decide

With the sandbox model, a relevant passage may score 0.69 and an unrelated one 0.64. Scores depend on the model, the text length and the topic, so a fixed cutoff ("only results above 0.7") silently drops good results for some questions and lets noise through for others. Use scores to **order** results, take the top k, and let the model judge relevance; that's also why the search tool doesn't show them.

## Where vectors win and lose

| Question | Keyword search | Vector search |
|---|---|---|
| "When should an agent ask a human before acting?" | misses | finds `human-in-the-loop` |
| "My login stopped working after I forgot my credentials" | finds nothing relevant | finds error-handling passages |
| `get_weather_forecast` (an exact name) | exact match | finds it, but with a small lead |

Vectors capture general meaning, so they are strong on paraphrases and synonyms, and weak on exact strings: tool names, error codes, product ids. In a big collection, an exact name can sink below passages that are merely "about the same topic". Lesson 5.3 combines both kinds of search.

## Variety in the results: MMR

The top results can repeat each other: overlapping neighbour chunks, or the same page published twice. Three near-identical passages waste the context. **Maximal Marginal Relevance (MMR)** picks results one at a time, each time taking the chunk with the best

```
λ · relevance − (1 − λ) · (similarity to the chunks already picked)
```

Both parts are cosine similarities. **Relevance** is the search score: the chunk compared with the query. The **similarity to the chunks already picked** is the chunk compared with each chosen one, taking the highest: how much it would repeat. In the first round nothing is picked, so the most relevant chunk always comes first.

λ (lambda, between 0 and 1; `lam` in the code) sets the balance: λ = 1 is the plain ranking, and lower values prefer variety. LangChain and LlamaIndex offer it as a search option.

Measure before you turn it on. In this corpus, sections are distinct and the top results for "What is prompt caching?" are five different `prompt-caching` chunks: the right answer. MMR at λ = 0.8 swaps the fifth for a cost article; at `0.5`, it pushes in prompt injection and RAG. It pays off when your collection has near-duplicates, or for broad questions where coverage matters more than depth.

## Key points

- An embedding is a vector where similar meaning means similar direction; compare with cosine similarity.
- Embed stored texts as passages and questions as queries, with the same model for both. A new model means re-embedding everything.
- A vector index is "embed once, compare to all": enough for thousands of chunks. Vector databases are for scale, filters and sharing.
- Batch embedding calls.
- Rank by score; don't rely on a fixed threshold.
- Vectors beat keywords on paraphrases and lose on exact names and codes.
- MMR trades relevance for variety: useful with near-duplicates, measured before it's kept.
