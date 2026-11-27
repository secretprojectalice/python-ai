---
id: m6-route
lesson: m6-route-parallel
title: Route by difficulty, search in parallel
timeout_s: 120
hints:
  - "The reducer: `found: Annotated[list[str], operator.add]`. Without it, two search branches writing found in the same step raise InvalidUpdateError."
  - "fan_out: `parts = state.get(\"parts\") or [state[\"question\"]]`, then one `Send(\"search\", {\"part\": part})` per part."
  - "build_graph: add the five nodes with the given factories (`make_answer_node(client, FAST_MODEL)` and `make_answer_node(client, STRONG_MODEL)`), then `add_conditional_edges(\"classify\", route, [...])`, `add_conditional_edges(\"split\", fan_out, [\"search\"])`, and plain edges for the rest."
---
One graph, two patterns: **routing** sends easy questions to a cheap model, and hard ones go through **parallel** searches to a capable model. All your code is in `route.py`, under the `# --- Yours` line.

```
START -> classify --easy--> answer_fast (Haiku) ------------------------------------> END
                  --else--> split --Send per part--> search (x N, in parallel) --> answer_strong (Sonnet) -> END
```

Given, in `route.py`:
- `FAST_MODEL = "claude-haiku-5-5"`, `STRONG_MODEL = "claude-sonnet-5-5"`.
- `SearchInput`: what one search branch gets, `{"part": <one sub-question>}`.
- Node factories (each returns a node function):

| Factory | The node | Returns |
|---|---|---|
| `make_classify_node(client)` | one FAST_MODEL call with structured output | `{"level": "easy"}` or `{"level": "hard"}` |
| `make_split_node(client)` | one FAST_MODEL call with structured output | `{"parts": ["prompt caching", "compaction"]}` |
| `make_search_node(chunks)` | BM25 over the chunks for `state["part"]`, no model call | `{"found": ["[caching#0] ...", "[caching#1] ..."]}` (up to 2) |
| `make_answer_node(client, model)` | one call to `model` with the question and the notes in `found` | `{"answer": "...", "model": model}` |

### 1. The `found` reducer, in `RouteState`

Every search branch returns `{"found": [...]}`, and they all run in the same step. By default a state field keeps one value per step, so LangGraph refuses several (`InvalidUpdateError`). Declare `found` with `operator.add` as its reducer, so the branches' lists are added together.

### 2. `route(state) -> str`

`"answer_fast"` if `state["level"]` is `"easy"`; `"split"` for anything else (when unsure, take the path with the capable model).

### 3. `fan_out(state) -> list[Send]`

One `Send("search", {"part": part})` per entry of `state["parts"]`, in order. If `parts` is missing or empty, one `Send` with the whole question: `{"part": state["question"]}`. (An empty list would start no branch, and the graph would end without an answer.)

### 4. `build_graph(client, chunks) -> CompiledStateGraph`

A `StateGraph(RouteState)` with five nodes, compiled:

| Node | From |
|---|---|
| `"classify"` | `make_classify_node(client)` |
| `"answer_fast"` | `make_answer_node(client, FAST_MODEL)` |
| `"split"` | `make_split_node(client)` |
| `"search"` | `make_search_node(chunks)` |
| `"answer_strong"` | `make_answer_node(client, STRONG_MODEL)` |

The edges:

| From | To | How |
|---|---|---|
| `START` | `"classify"` | a plain edge |
| `"classify"` | `"answer_fast"` or `"split"` | a branch: `route` decides |
| `"split"` | `"search"`, once per part | a branch: `fan_out` returns the `Send`s |
| `"search"` | `"answer_strong"` | a plain edge |
| `"answer_fast"`, `"answer_strong"` | `END` | plain edges |

A branch is `add_conditional_edges(<from>, <function>, <targets>)`. The third argument lists every node the function can lead to: `["answer_fast", "split"]` for `route`, and `["search"]` for `fan_out` (each `Send` names `"search"`). LangGraph uses the list to check and draw the graph before it runs. `"answer_strong"` runs **once**, after all the search branches have finished.

**Run** asks an easy and a hard question, prints each one's path through the graph, which model answered and what the calls cost: 2 cheap calls for the easy one; the hard one adds parallel searches and one Sonnet call. **Check** replays hand-written responses.
