---
id: m5-project-v5
title: "Project: Research Assistant v5"
minutes: 15
---
# Project: Research Assistant v5

> **Why this matters for agents:** this is where retrieval becomes part of an agent. Chunks, an index, fusion and citations are each a few lines; together they turn "the model read some documents" into "every part of the answer points to the passage it came from".

## What you're building

```python
index = VectorIndex(local_embedder())
index.add(chunks)                                   # the library, chunked and embedded once
assistant = ResearchAssistant(client, model=model, tools=[search_corpus_tool(index)], ...)
reply = assistant.ask("When should an agent ask a human before acting?")
reply.text       # "... ask before anything irreversible [1] ..."
reply.sources    # ["[1] human-in-the-loop#1: ..."]
reply.grounded   # True
```

| Part | From |
|---|---|
| Chunks with title and heading | 5.1 (given) |
| The vector index | 5.2 (given) |
| BM25 and `fuse` | 5.3 (given) |
| `search_result` blocks and `cited_answer` | 5.4 (given) |
| Memory, caching, budget, clearing, compaction, rollback | v4 (yours) |

New in this step: one tool that combines the pieces, and a swap of the citation check.

## One tool, the whole module

```
query
  |-> BM25 over the chunks        top 20 ids  \
  |                                             fuse -> top 3 ids -> search_result blocks
  |-> vector search over the chunks top 20 ids /
```

The model sees one tool, `search_corpus`. Inside, keyword and meaning searches each rank 20 candidates, fusion picks the 3 that both agree on most, and the result goes back as blocks the API can cite.

v4 searched whole documents and then read one, 1,000 characters per page. v5 returns the passages themselves: no second call to read, and each passage is small enough to cite exactly.

## The swap: citations from the API

Since v2, the model wrote `[id]` after each claim and your code checked that it had read that document. That check only knew the id. With API citations:

| | v2 to v4: `[id]` in the text | v5: API citations |
|---|---|---|
| Who writes it | the model | the API |
| What it points to | a whole document | the exact passage |
| What code can check | the id was read | the quoted text is in your search result |
| No citation at all | nothing to check | `grounded` is False: show it with care |

So the old check goes completely: `CITATION_RULE`, `check_citations`, `read_ids` and `Reply.unverified`. Keeping both would mean two sources of truth for the same question: what is this answer based on?

## Two versions, the same library

Run shows v4's and v5's top 3 for the same questions. On this small library both usually find the right document: the gain isn't more hits, it's the passage instead of the document, and a citation instead of an id. A question the library doesn't cover still gets three passages from v5 (vector search always returns something), so the answer depends on the model saying "not covered", and `grounded` tells you when it didn't cite anything.

## Key points

- A retrieval tool can be one function: two rankings, fused, cut to k, returned as `search_result` blocks.
- Return passages, not documents: the model needs no extra read call, and citations point exactly.
- API citations replace citations the model writes. Remove the old check instead of keeping two.
- `grounded` is the signal for "answered from the library" vs "answered from somewhere else".
