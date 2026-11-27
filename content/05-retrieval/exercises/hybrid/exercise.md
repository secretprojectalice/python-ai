---
id: m5-hybrid
lesson: m5-better-retrieval
title: Measure, fuse, rerank
timeout_s: 180
hints:
  - "Follow the Step by step part under each function: the code goes into the function body in that order, with the indentation shown."
  - "A test fails? Read its name and message: it says which rule broke (for example ties in order of id, or a repeated id from the model)."
---
Three tools for better retrieval: a number that says how good a search is, a way to merge two searches, and a model that reorders the results. All your code is in `retrieval.py`, in the three function bodies under the `# --- Yours` line: replace each `# TODO` and `raise NotImplementedError`. Each function has a spec (what it must do) and a **Step by step** part (the code, piece by piece, with why).

Given:
- `bm25.py`: `bm25_search(texts, query, k)`, keyword search with BM25 scoring (see the lesson).
- `index.py`: lesson 5.2's `VectorIndex`; `chunks.py`, `corpus.py`, `embed.py` as before.
- In `retrieval.py`: `Search`, the type of a search function (a query in, chunk ids out, best first); `RERANK_PROMPT`, `RERANK_MAX_TOKENS`, `SCHEMA` and `Ranking` (`ids: list[str]`) for the rerank call; and `rerank_message(query, chunks)`, the user message:

```
Question: What is a tool?

Passages:

[caching#0]
T > H

The cache keeps a prefix.

[tools#0]
...
```

### 1. `hit_rate(eval_set, search, k) -> float`

`eval_set` is a list of `(question, doc_id)` pairs, for example `[("Why does a timestamp break the cache?", "prompt-caching"), ...]`. `search(question)` returns chunk ids such as `"prompt-caching#2"`; the document id is the part before `#`.

A question is a **hit** if one of the first `k` ids belongs to its document: `"prompt-caching#2"` counts for `"prompt-caching"`, but `"prompt-caching-costs#0"` doesn't (compare the whole document id, not its start). Return the share of hits, from `0.0` to `1.0`: 2 hits out of 3 questions is `2 / 3`. An empty `eval_set` returns `0.0`.

**Step by step** (code with the indentation it has inside the function):

1. Handle the empty case first, because dividing by 0 would crash:
   ```python
       if not eval_set:
           return 0.0
   ```
2. Count the hits, one question at a time:
   ```python
       hits = 0
       for question, doc_id in eval_set:
   ```
3. Run the search and keep only the first `k` ids: that's what the agent would see. Turn each id into its document id (`"prompt-caching#2"` becomes `"prompt-caching"`). A set is enough, because you only ask whether the expected id is in it:
   ```python
           found = {chunk_id.split("#")[0] for chunk_id in search(question)[:k]}
   ```
4. It's a hit if the expected document is among them. `doc_id in found` is `True` or `False`, and Python adds `True` as 1. Comparing whole ids with `in` on a set is what keeps `"prompt-caching-costs"` from counting for `"prompt-caching"`:
   ```python
           hits += doc_id in found
   ```
5. After the loop, return the share:
   ```python
       return hits / len(eval_set)
   ```

### 2. `fuse(rankings, k=60) -> list[str]`

Reciprocal rank fusion. `rankings` is a list of id lists, each best first. Every id gets `1 / (k + rank)` from each ranking it appears in, with `rank` 1 for the first place; an id missing from a ranking gets nothing from it. Return **all** ids, highest total first; equal totals in order of id.

```
fuse([["a", "b"], ["b", "c"]])     # b: 1/62 + 1/61, a: 1/61, c: 1/62
-> ["b", "a", "c"]
```

**Step by step:**

1. One running total per id. A dict, because the same id comes up in several rankings:
   ```python
       scores: dict[str, float] = {}
   ```
2. Go through every ranking, and through every id in it with its rank. `enumerate(..., start=1)` numbers them 1, 2, 3, matching "rank 1 = first" (the default would start at 0 and give the first place `1 / 60`):
   ```python
       for ranking in rankings:
           for rank, id_ in enumerate(ranking, start=1):
   ```
3. Add this ranking's points to the id's total. `scores.get(id_, 0.0)` is 0 the first time the id appears. An id missing from a ranking simply never gets points from it:
   ```python
               scores[id_] = scores.get(id_, 0.0) + 1 / (k + rank)
   ```
4. Return all ids, highest total first. Sorting a dict sorts its keys; the key `(-score, id)` puts high totals first (minus flips the order) and breaks ties by id, so the result is the same on every run:
   ```python
       return sorted(scores, key=lambda id_: (-scores[id_], id_))
   ```

### 3. `rerank(client, model, query, chunks, keep) -> list[Chunk]`

- No chunks: return `[]` without a call.
- **One call:** `client.messages.create` with `model`, `max_tokens=RERANK_MAX_TOKENS`, `system=RERANK_PROMPT`, `output_config={"format": {"type": "json_schema", "schema": SCHEMA}}`, and one user message whose content is `rerank_message(query, chunks)`.
- **A failed answer never loses results.** If `stop_reason` is `"max_tokens"` or `"refusal"`, or the text isn't valid for `Ranking` (pydantic raises `ValidationError`), return `chunks[:keep]`: the order you were given.
- **A sloppy answer is cleaned up.** Go through the returned ids in order: skip an id that isn't one of the given chunks, and skip one you already took. Then add the chunks the model left out, in their original order. Return the first `keep`.

For example, with chunks `caching#0, caching#1, tools#0` and the answer `{"ids": ["memory#9", "tools#0", "tools#0"]}`, the result is `tools#0, caching#0, caching#1`.

**Step by step:**

1. Nothing to rank: don't pay for a call.
   ```python
       if not chunks:
           return []
   ```
2. The call. It's lesson 1.3's structured output: `output_config` makes the model answer with JSON that matches `SCHEMA` (`{"ids": [...]}`). The system prompt says what to do; the user message carries the question and the passages:
   ```python
       response = client.messages.create(
           model=model,
           max_tokens=RERANK_MAX_TOKENS,
           system=RERANK_PROMPT,
           output_config={"format": {"type": "json_schema", "schema": SCHEMA}},
           messages=[{"role": "user", "content": rerank_message(query, chunks)}],
       )
   ```
3. First fallback: an answer cut off by `max_tokens` is unfinished JSON, and a refusal has no ranking. Return the order you were given, cut to `keep`: the search still works, just without reranking:
   ```python
       if response.stop_reason in ("max_tokens", "refusal"):
           return chunks[:keep]
   ```
4. Take the text of the answer. `content` is a list of blocks, and only text blocks have `.text`:
   ```python
       raw = "".join(block.text for block in response.content if block.type == "text")
   ```
5. Second fallback: parse the text with pydantic. If it isn't valid JSON, or has no `ids` list, `model_validate_json` raises `ValidationError`, and you return the original order again:
   ```python
       try:
           ids = Ranking.model_validate_json(raw).ids
       except ValidationError:
           return chunks[:keep]
   ```
6. Clean up the ids. `by_id` finds a chunk by its id. Take the model's ids in its order, but only ids of the given chunks (skip invented ones like `memory#9`) and only once (skip repeats):
   ```python
       by_id = {c.id: c for c in chunks}
       ordered: list[Chunk] = []
       for id_ in ids:
           if id_ in by_id and by_id[id_] not in ordered:
               ordered.append(by_id[id_])
   ```
7. Add back the chunks the model left out, in their original order (a model that returns 3 ids out of 20 must not shrink the results), then keep the first `keep`:
   ```python
       ordered += [c for c in chunks if c not in ordered]
       return ordered[:keep]
   ```

**Run** measures five searches on 14 labelled questions (keyword, BM25, vector, hybrid, and hybrid + rerank, which makes 14 calls to your model) and lists what each one misses. **Check** replays hand-written responses.
