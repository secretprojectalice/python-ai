---
id: m2-tool-design
title: Designing good tools
minutes: 15
---
# Designing good tools

> **Why this matters for agents:** an agent is only as good as its tools, and the model judges a tool by three things: its **name**, its **description** and its **input schema**. It never sees your code. A vague description means the tool is called at the wrong time or not at all; a sloppy result wastes tokens and buries the answer; a bare traceback leaves the model guessing. Most "the model is dumb" problems in agents are really tool design problems.

## Think of the model as a new colleague

Design each tool as you would a function for a smart colleague who has never seen your codebase and **can only read its documentation**. That colleague needs to know: what does it do, when should I use it, what do I pass in, and what comes back?

```python
# What the model sees, before and after
{"name": "query", "description": "Query.",
 "input_schema": {"type": "object", "properties": {"q": {"type": "string"}}}}

{"name": "search_papers",
 "description": "Search the paper library by keywords. A paper matches when every word appears "
                "in its title or summary. Returns one line per paper: [paper-id] Title (year). "
                "Use this when you need papers on a topic; then call get_paper with an id.",
 "input_schema": {"type": "object",
                  "properties": {"query": {"type": "string",
                                           "description": "One to three keywords, e.g. 'agent memory'"}},
                  "required": ["query"]}}
```

## Names

Use specific, verb-first `snake_case` names: `search_papers`, `get_paper`, `send_email`. Avoid generic names like `query`, `fetch` or `run`: once an agent has ten tools, the name is how the model tells them apart. If tools come from different systems, a shared prefix helps (`github_list_issues`, `jira_list_issues`).

## Descriptions

This is the most important part of a tool. A good description is a few sentences that say:

- **what it does** and **what it returns** (the format, so the model knows what to expect);
- **when to use it**, ideally as an explicit trigger: "Use this when the user asks about ...". Current models decide whether to call a tool largely from this sentence;
- **when not to use it**, or which tool to use instead, if two tools could be confused;
- **limits**: how many results, which date range, what it can't do.

## Input schemas

- Give **every input a description**, with an example for anything that has a format: "A date in YYYY-MM-DD format, for example 2026-03-01".
- Use `enum` when there is a fixed set of values: `{"type": "string", "enum": ["general", "news"]}`.
- Mark only truly necessary inputs as `required`, and give the others sensible defaults.
- Take inputs the model **can know**: an id that search returned, not an internal row number or database key it has never seen.

## How many tools, and how big?

One tool per **meaningful action** usually works best. Don't wrap every API endpoint as a tool: a `find_customer` that searches by name or email beats three separate lookups. But don't build one "do anything" tool with a `mode` parameter either: it hides the choices the model has to make. And keep the set focused: every tool's definition is sent on every call, and more tools means more chances to pick the wrong one.

## Results

Return what the model needs for its **next step**, in a form it reads easily:

- **Compact:** one line per search hit, not a JSON dump of every column. Results stay in the history, so every later call pays for them again as input tokens.
- **No internal noise:** drop fields like `_row` or `_source` that only matter to your code.
- **Identifiers for follow-up:** include the id the model needs to call the next tool.
- **Long text cut down, visibly:** `... [truncated]` tells the model it hasn't seen everything. A silent cut is worse than none.
- **Empty is an answer, not an error:** "No papers match 'quantum cats'. Try fewer or more general words." tells the model what to do next.

## Errors the model can act on

When a call can't succeed, return an error **written for the model**, with `"is_error": true` (lesson 1.4). Say what was wrong and what would work:

| Instead of | Return |
|---|---|
| `IndexError: list index out of range` | `No paper with id '17'. Use search_papers to find paper ids.` |
| `ValueError: time data 'March 2026' does not match format '%Y-%m-%d'` | `since must be a date in YYYY-MM-DD format, for example 2026-03-01; got 'March 2026'.` |

With the second message, the model almost always fixes its input on the next turn. With the first, it guesses.

## Key points

- The model sees only the name, description and input schema: write them as documentation.
- Descriptions say what the tool does, what it returns, and **when** to use it.
- Describe every input; give formats with examples; use `enum` for fixed choices; take ids the model can know.
- One tool per meaningful action; keep the tool set small.
- Results: compact, readable, with ids for the next call; truncate visibly; empty results guide the next step.
- Errors explain what went wrong and how to fix it.
