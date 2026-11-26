---
id: m5-vector-search
lesson: m5-vector-search
title: Vector search
timeout_s: 120
hints:
  - "add: `if not chunks: return`, then `vectors = self.embed([c.text for c in chunks], \"passage\")`, then `self.chunks.extend(chunks)` and `self.vectors.extend(vectors)`."
  - "search: `[query_vector] = self.embed([query], \"query\")` (one text in, one vector out). Pair each chunk with its vector using `zip(self.chunks, self.vectors, strict=True)`, score with `cosine`, then `sort(key=lambda pair: (-pair[1], pair[0].id))` and slice `[:k]`."
  - "search_tool: define `def search_corpus(query: str) -> str:` inside `search_tool`, so it can use `index`, and pass it as the Tool's function: `Tool(\"search_corpus\", SEARCH_DESCRIPTION, schema, search_corpus, read_only=True)`."
---
Build an in-memory vector index over the chunks from lesson 5.1, and give an agent a tool that searches it by meaning.

Given:
- `chunks.py` (lesson 5.1's solution: `Chunk`, `chunk_document`), `corpus.py`, and `tools.py` (`Tool`, `call_tool`).
- `embed.py`:
  - `Embed`, the type of an embed function: `embed(texts, kind)` takes a `list[str]` and `kind`, which is `"passage"` or `"query"`, and returns a `list[list[float]]`: one vector per text, in the same order.
  - `local_embedder()`: the real one, used by Run. Your code never calls it: the index gets an embed function in its constructor, so the tests can pass a fake.
  - `cosine(a, b)`: the similarity of two vectors, from -1.0 to 1.0 (`cosine([1, 0], [2, 0]) == 1.0`).
  - `mmr(...)`: used by Run only (see the lesson).

All your code is in `index.py`. `VectorIndex` keeps two lists side by side: `self.chunks[i]` and its vector `self.vectors[i]`.

### 1. `add(self, chunks: list[Chunk]) -> None`

- Embed the `text` of **all** the chunks in **one** call, with kind `"passage"`. Embedding APIs take a batch per request; one call per chunk is many times slower and, with a hosted API, more requests to pay for.
- Append the chunks to `self.chunks` and the returned vectors to `self.vectors`, in the same order. `add` can be called more than once: keep what is already there.
- An empty list does nothing: no embed call.

### 2. `search(self, query: str, k: int) -> list[tuple[Chunk, float]]`

- If the index is empty, return `[]` without calling `embed`.
- Otherwise embed the query: `self.embed([query], "query")` returns a list with one vector.
- Score every chunk: `cosine(query_vector, chunk_vector)`.
- Return the `k` best as `(chunk, score)` pairs, highest score first; equal scores in order of `chunk.id` (`"caching#1"` before `"tools#0"`). If the index has fewer than `k` chunks, return them all.

For example, with chunks whose vectors are `caching#0: [1, 0, 0]` and `tools#0: [0, 1, 0]`, a query embedded as `[1, 0, 0]` and `k=2` gives `[(caching#0 chunk, 1.0), (tools#0 chunk, 0.0)]`.

### 3. `search_tool(index: VectorIndex) -> Tool`

A `Tool` named `"search_corpus"`, with `SEARCH_DESCRIPTION` (given), `read_only=True`, and this input schema:

```python
{"type": "object", "properties": {"query": {"type": "string"}}, "required": ["query"]}
```

Its function takes `query` and returns the top `SEARCH_K` (3) chunks of `index.search(query, SEARCH_K)`: for each, the id in square brackets on one line, then the chunk's `text`, with a blank line between chunks. No scores: the model can't do anything useful with them. With an empty index, it returns `No passages: the index is empty.`

```
[prompt-caching#2]
Prompt caching > Prefix matching is exact

The cache matches the beginning of the prompt byte for byte. ...

[prompt-caching#4]
Prompt caching > Things to watch

Caches expire after a period without use, ...
```

**Run** embeds the whole corpus with the local model (about 15 seconds on the sandbox's one CPU), compares keyword and vector search, shows MMR, and prints what the model would see from your tool. **Check** uses a fake embed function with 3-number vectors.
