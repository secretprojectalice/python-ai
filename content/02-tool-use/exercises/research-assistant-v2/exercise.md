---
id: m2-research-assistant-v2
lesson: m2-project-v2
title: Research Assistant v2
kind: project_step
previous: m1-research-assistant-v1
timeout_s: 180
uses_search: true
hints:
  - "check_citations: `cited = list(dict.fromkeys(CITATION.findall(text)))` keeps each id once, in order. Then two list comprehensions: ids in `read_ids`, and ids not in it."
  - "make_trim_result returns an inner function `def trim_result(tool_name, tool_input, result):`. Return `None` when `len(result) <= max_chars`, otherwise the cut text plus the note."
  - "In ask: next to `checkpoint`, keep `read_before = set(self.read_ids)`, and in the `except` block restore `self.read_ids = read_before` before `raise`."
  - "In the loop: `result = run_with_hooks(block, self.tools, self.before, self.after, self.approve)`; then `if block.name == \"read_document\" and not result.get(\"is_error\"): self.read_ids.add(block.input[\"doc_id\"])`. Before returning the Reply: `sources, unverified = check_citations(text, self.read_ids)`."
---
Version 2 of your Research Assistant searches and reads (lesson 2.4), runs every tool call through hooks (lesson 2.5), and checks its own citations. This step starts from **your `assistant.py` from v1** (or v1's reference solution, if you haven't passed it).

Given: `tools.py` (v1's notebook, `Tool` with `read_only`, the hook types), `sources.py` and `research.py` (your 2.4 code: `make_source`, `research_tools(source)`), `hooks.py` (2.5's `run_with_hooks`, `make_approve_writes`, `redact_secrets`), and `CITATION_RULE` and `CITATION` in `citations.py`.

### New: `citations.py`

**`check_citations(text, read_ids) -> (sources, unverified)`**: find every citation in `text` with the given `CITATION` regex (`group(1)` is the id). Keep each id once, in order of first appearance. `sources` are the ids in `read_ids`; `unverified` are the others.

```python
check_citations("A [b-doc]. B [a-doc]. C [b-doc]. D [c-doc].", {"a-doc", "b-doc"})
# (["b-doc", "a-doc"], ["c-doc"])
```

### New: `trim.py`

**`make_trim_result(max_chars)`** returns an after-hook. A result of at most `max_chars` characters stays as it is (return `None`). A longer one is cut to its first `max_chars` characters, followed by a new line and a note:

```python
make_trim_result(10)("search", {}, "0123456789abcdef")
# "0123456789\n[trimmed: showing 10 of 16 characters]"
```

### Changes to your `assistant.py`

1. **`Reply`** gets two more fields, after `turns`: `sources: list[str]` and `unverified: list[str]`, both defaulting to an empty list (`field(default_factory=list)` from `dataclasses`).
2. **`ResearchAssistant.__init__`** gets three more keyword arguments, stored as attributes with the same names:
   - `before: list[BeforeHook] | None = None` and `after: list[AfterHook] | None = None`, stored as lists (`None` becomes `[]`);
   - `approve: Approver = lambda question: False`: with no human to ask, anything a hook asks about is denied.

   The default `system` becomes `SYSTEM_PROMPT + "\n\n" + CITATION_RULE`. Also add `self.read_ids: set[str] = set()`: the documents read in this session. Import what you need from `tools`, `hooks` and `citations`.
3. **Tool calls** go through the hooks: replace your own tool-running code with `run_with_hooks(block, self.tools, self.before, self.after, self.approve)`, which returns the `tool_result` dict. After each call to `read_document` whose result is **not** an error, add `block.input["doc_id"]` to `self.read_ids`.
4. **The answer**: before returning the `Reply`, split its citations with `check_citations(text, self.read_ids)` and fill in `sources` and `unverified`.
5. **Rollback**: a failed question already removes its messages (v1). It must now also undo its reads: restore `self.read_ids` to what it was before the question. The model no longer sees those documents, so citing them later isn't backed by anything.

Everything else from v1 stays: the budget, the turn cap, the rollback of messages.

**Run** holds a 2-question session with a real model: Tavily with your key, the corpus otherwise. It uses `redact_secrets`, a 1500-character trim and approval for notes, and prints each answer with its read-and-cited sources and anything cited but never read. **Check** replays hand-written model responses over the corpus.
