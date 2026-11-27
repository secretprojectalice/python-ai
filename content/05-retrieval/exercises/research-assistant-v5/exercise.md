---
id: m5-research-assistant-v5
lesson: m5-project-v5
title: Research Assistant v5
kind: project_step
previous: m4-research-assistant-v4
timeout_s: 240
hints:
  - "Step 1: follow its Step by step part; the code goes into the body of search_corpus_tool in that order, with the indentation shown."
  - "Step 2: search assistant.py for read_ids, check_citations, CITATION_RULE and unverified: every one of them goes, as the before/after snippets show."
---
Version 5 of your Research Assistant answers from the library: a hybrid search over the chunked articles, with citations from the API. This step starts from **your `assistant.py` from v4** (or v4's reference solution). You write one tool and swap the citation check.

Given: everything from v4, plus Module 5's pieces as reference solutions: `chunks.py` (5.1), `embed.py` and `index.py` (5.2), `bm25.py` and `retrieval.py` with `fuse` (5.3), and `grounded.py` (5.4: `to_search_results`, `cited_answer`, `Answer`, and `GROUNDED_RULE` for the system prompt). Two given files changed so that a tool can return a list of blocks: `tools.call_tool` passes a list through instead of turning it into text, and `run_with_hooks` runs the after-hooks (redact, trim) on text results only.

**Web search is off in v5:** the assistant searches the library only, so the Tavily key isn't used.

### Step 1: `search_corpus_tool(index) -> Tool`, in `library.py`

The whole module in one tool. Its function takes a `query` and:

1. ranks the chunks with BM25 (`bm25_search(texts, query, WIDE)`, where `texts` maps each chunk id to its text);
2. ranks them by meaning (`index.search(query, WIDE)`, keeping the chunk ids);
3. merges the two rankings with `fuse` and keeps the first `SEARCH_K` (3) ids;
4. returns `to_search_results(...)` of those chunks: `search_result` blocks, or `"No passages found."` for an empty index.

The tool: `Tool("search_corpus", SEARCH_DESCRIPTION, SEARCH_SCHEMA, <the function>, read_only=True)`. `SEARCH_K`, `WIDE`, `SEARCH_DESCRIPTION` and `SEARCH_SCHEMA` are given in `library.py`.

**Step by step:**

1. Build two lookups once, when the tool is made: `bm25_search` wants the texts by id, and at the end you turn ids back into chunks:
   ```python
       texts = {chunk.id: chunk.text for chunk in index.chunks}
       by_id = {chunk.id: chunk for chunk in index.chunks}
   ```
2. The tool's function is defined inside, so it can use `index`, `texts` and `by_id` (lesson 5.2's `search_tool` did the same). First the two rankings, each `WIDE` long: fusion works best when both lists go deeper than what you keep:
   ```python
       def search_corpus(query: str) -> list[dict[str, Any]] | str:
           keyword = bm25_search(texts, query, WIDE)
           vector = [chunk.id for chunk, _ in index.search(query, WIDE)]
   ```
3. Merge by position (lesson 5.3) and keep what the model gets:
   ```python
           best = fuse([keyword, vector])[:SEARCH_K]
   ```
4. Turn the ids back into chunks and return citable blocks (lesson 5.4). With an empty index, `best` is empty and `to_search_results` returns `"No passages found."`:
   ```python
           return to_search_results([by_id[id_] for id_ in best])
   ```
5. Return the tool, after the function (back at 4 spaces). Read-only, because searching changes nothing, so v4's approval hook lets it run:
   ```python
       return Tool("search_corpus", SEARCH_DESCRIPTION, SEARCH_SCHEMA, search_corpus, read_only=True)
   ```

**Run it now.** The table shows v4's search next to yours. Then the assistant answers, but under each answer you see `(v4's [id] check: it can't see the API's citations. Do step 2.)`: the answers carry API citations, and v4 still looks for `[id]` in the text.

### Step 2: API citations replace v2's check, in `assistant.py`

v2's check (`check_citations`) found `[id]` in the text and compared it with the documents `read_document` returned. v5 has no `read_document`, and the API now says exactly which passage each part of the answer comes from. Remove the old check everywhere and use `cited_answer`. Snippets below are from v4's reference solution; find the same lines in yours.

**a. Imports.**

```python
# before
from citations import CITATION_RULE, check_citations
# after
from grounded import GROUNDED_RULE, cited_answer
```

**b. `Reply`:** `unverified` goes; `grounded` comes right after `sources`.

```python
# before
    sources: list[str] = field(default_factory=list)  # cited and read in this session
    unverified: list[str] = field(default_factory=list)  # cited but never read
# after
    sources: list[str] = field(default_factory=list)  # "[n] <source>: <cited text>"
    grounded: bool = False  # True if the answer cites at least one passage
```

**c. The system prompt,** in the `__init__` parameters:

```python
# before
        system: str = SYSTEM_PROMPT + "\n\n" + CITATION_RULE,
# after
        system: str = SYSTEM_PROMPT + "\n\n" + GROUNDED_RULE,
```

**d. `read_ids` goes,** in three places: it tracked what `read_document` returned, only for the old check.

```python
# __init__: delete this line
        self.read_ids: set[str] = set()  # documents read_document returned in this session

# ask: before
        snapshot, read_before = list(self.messages), set(self.read_ids)
# ask: after
        snapshot = list(self.messages)

# ask, in the except block: delete this line
            self.read_ids = read_before  # ...and the documents it read are gone with it

# the loop, where tools run: delete these two lines
                    if block.name == "read_document" and not result.get("is_error"):
                        self.read_ids.add(str(block.input["doc_id"]))
```

**e. The final answer,** where the loop returns the `Reply`:

```python
# before
                text = "".join(block.text for block in response.content if block.type == "text")
                sources, unverified = check_citations(text, self.read_ids)
                return Reply(text=text, turns=turn, sources=sources, unverified=unverified)
# after
                answer = cited_answer(response)
                return Reply(
                    text=answer.text,
                    turns=turn,
                    sources=answer.sources,
                    grounded=answer.grounded,
                )
```

Everything else from v4 stays: memory, caching, the budget, clearing, compaction, rollback. A search counts as reading outside memory, so a memory write after it still goes through v4's rules as `source: tool`.

**Run** builds the index, shows v4's and v5's top 3 for three questions (a paraphrase, an exact name, and one the library doesn't cover), then asks them: each answer with its numbered sources and whether it is grounded. **Check** replays hand-written responses with a fake embedder.
