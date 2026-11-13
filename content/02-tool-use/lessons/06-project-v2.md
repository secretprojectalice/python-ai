---
id: m2-project-v2
title: "Project: Research Assistant v2"
minutes: 20
---
# Project: Research Assistant v2

> **Why this matters for agents:** a research assistant is only useful if you can check what it says. "Cite your sources" in a prompt isn't enough: models sometimes cite a document they only saw in a search list, or one that doesn't exist. Version 2 gives the assistant real search and reading tools, puts every call through hooks, and **checks** each citation against what the assistant actually read.

## What you're building

```python
source = make_source()                       # Tavily with your key, the corpus otherwise
tools = research_tools(source) + notebook.tools()
assistant = ResearchAssistant(
    client, model=model, tools=tools,
    before=[make_approve_writes(tools_by_name)],
    after=[redact_secrets, make_trim_result(1500)],
    approve=ask_the_user,
)
reply = assistant.ask("How does prompt caching lower the cost of an agent?")
reply.sources      # ["prompt-caching"]: cited, and read with read_document
reply.unverified   # ["cost-control"]: cited, but never read
```

You continue **your own** `assistant.py` from v1. Most parts come from this module:

| Part | From |
|---|---|
| `search` and `read_document`, Tavily or the corpus | 2.4 (given: your code) |
| `run_with_hooks`, `make_approve_writes`, `redact_secrets` | 2.5 (given: your code) |
| Tools marked `read_only`, writes approved | 2.3, 2.5 |
| Session history, budget, turn cap, rollback | v1 |

New in this step: a **trimming** after-hook and **checked citations**.

## Trimming: a cap, said out loud

Lesson 2.4 pages documents, but other results can still be long: a search over the web, a notes list after a long session. A trimming after-hook is a last line of defence: every result, from every tool, stays under a limit, and the note says how much was cut, so the model knows it hasn't seen everything. Module 3 covers smarter ways to keep the context small.

## Citations you can check

Ask for citations in a form code can find: the document's id in square brackets, right after the sentence it supports. Ids work for corpus documents and URLs alike:

```
Prompt caching reuses the unchanged start of a prompt [prompt-caching].
```

Then check them. The assistant knows which documents `read_document` returned while it worked. Every cited id is either:

- **a source**: the assistant read it in this session, so the claim can be traced back to a text;
- **unverified**: cited but never read. Maybe it was only seen in search results, or it doesn't exist at all.

Show both to the user, and treat unverified citations as a warning sign. What to do about them (retry, ask the model to fix the answer, refuse) is a product decision; this step only makes the problem visible.

**Reads belong to the history.** A document counts as read only while its text is in the conversation. When a failed question is rolled back (v1), its tool results disappear from the history, so its reads must be forgotten too.

Module 5 goes further: citing exact passages instead of whole documents, and checking that a passage really supports the sentence.

## Key points

- Ask for citations as ids in square brackets, so code can find them.
- Check them: cited and read is a source; cited but never read is unverified, and the user should see it.
- Reads are part of the history: roll them back with a failed question.
- Every tool call goes through hooks: approval for writes, redaction and trimming for results.
