---
id: m2-tool-design
lesson: m2-tool-design
title: Rewrite three bad tools
timeout_s: 120
hints:
  - "Start with the specs: they're plain data. For each tool, write the name, a description of 2 to 4 sentences (what it does, what it returns, and a sentence starting with \"Use this when\"), and a `description` for every input. Then rename the functions and their parameters to match the input names."
  - "Matching in `search_papers`: `words = query.lower().split()`, then keep a paper when `all(w in text for w in words)`, where `text` is the title and summary joined and lowercased. For the order, sort twice: first by id, then by year with `reverse=True`. Python's sort is stable, so ties keep the id order."
  - "Errors: `raise ToolError(\"...\")` with the exact message from the task. For dates, `datetime.strptime(since, \"%Y-%m-%d\")` raises `ValueError` on a bad format: catch it and raise the `ToolError` instead. An empty result is not an error: return the message as normal text."
---
`tools.py` has three tools that work, but that a model uses badly: vague names, one-word descriptions, a dump of raw JSON including internal fields, row numbers instead of ids, and errors that are Python tracebacks. **Rewrite them.** Keep `TOOLS` as the list of the three tools (`Tool(name, description, input_schema, fn)`, from `agent.py`). `library.py` holds the data; don't edit it or `agent.py`.

**Run first, before changing anything**: a real agent tries to answer a question with the bad tools. Every call and what the model got back is printed, so you see the tools from the model's side. Run again after your rewrite and compare.

### The specs

For **all three** tools:
- the description has at least 20 words and includes a sentence starting with **"Use this when"**;
- every input in `input_schema["properties"]` has a `"description"`.

### 1. `query` becomes `search_papers(query, limit=5)`

- Inputs: `query` (string, required) and `limit` (integer, optional).
- A paper matches when **every word** of the query appears in its title or summary. Compare in lowercase, with a plain substring check (`word in text`), no regular expressions and no whole-word matching. Words are split on whitespace. For example, the query `Memory agents` gives the words `memory` and `agents`, and `"agents" in "... language agents with ..."` is `True`; `"agent"` would also match `"agents"`, and `"the"` matches `"other"`.
- Order: newest `year` first; papers with the same year by `id`, A to Z. Return at most `limit` papers.
- Output: one line per paper, `[<id>] <title> (<year>)`, joined with `\n`. For example:
  ```
  [memgpt-2023] MemGPT: Towards LLMs as Operating Systems (2023)
  [react-2022] ReAct: Synergizing Reasoning and Acting in Language Models (2022)
  ```
- No match: **return** (not raise) `No papers match '<query>'. Try fewer or more general words.`
- `limit` below 1 or above 10: raise `ToolError("limit must be between 1 and 10; got <limit>.")`, for example `got 50.`

### 2. `fetch` becomes `get_paper(paper_id)`

- Input: `paper_id` (string, required): an id like `react-2022`, not a row number. The tool's description must mention `search_papers`, where ids come from.
- Output: four lines: the same first line as in search, then `Authors: <authors>`, `Added: <added>`, and the summary. A summary longer than 300 characters is cut to its first 300 characters plus `... [truncated]`. For example:
  ```
  [memgpt-2023] MemGPT: Towards LLMs as Operating Systems (2023)
  Authors: Packer et al.
  Added: 2026-08-04
  Treats the context window like main memory and ...
  ```
- Unknown id: raise `ToolError("No paper with id '<paper_id>'. Use search_papers to find paper ids.")`

### 3. `papers_by_date` becomes `list_new_papers(since)`

- Input: `since` (string, required). Its description must name the format `YYYY-MM-DD` and give an example date, such as `2026-03-01`.
- Output: papers whose `added` date is on or after `since`; most recently added first, ties by `id`. One line each: the search line plus `, added <added>`, for example `[memgpt-2023] MemGPT: Towards LLMs as Operating Systems (2023), added 2026-08-04`.
- None: return `No papers added since <since>.`
- Not a valid `YYYY-MM-DD` date (for example `March 2026` or `2026-13-01`): raise `ToolError("since must be a date in YYYY-MM-DD format, for example 2026-03-01; got '<since>'.")`

`ToolError` messages go back to the model exactly as written (`agent.py` adds `is_error`), so write them as instructions. **Check** tests the specs and the outputs; no model calls.
