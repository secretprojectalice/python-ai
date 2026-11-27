---
id: m6-chain
lesson: m6-workflows
title: A prompt chain with a gate
timeout_s: 90
hints:
  - "outline_ok: `lines = [line.strip() for line in outline.splitlines() if line.strip()]`, then check the count against both limits and `all(line.startswith(\"- \") for line in lines)`."
  - "Nodes as closures inside build_chain, so they can use `client` and `model`: `def outline(state: ChainState) -> ChainState: return {\"outline\": ask(client, model, OUTLINE_PROMPT, state[\"topic\"])}`. The write node is the same shape, with `write_message(...)` as the text."
  - "The branch: a function `gate(state) -> str` that returns \"write\" or \"reject\", then `graph.add_conditional_edges(\"outline\", gate, [\"write\", \"reject\"])`. Finish with `graph.compile()`."
---
Build Anthropic's prompt-chaining example as a LangGraph graph: write an outline, check it in code, and only then write the article. All your code is in `chain.py`, under the `# --- Yours` line.

```
START -> outline -> gate (your code, no model call) --pass--> write  -> END
                                                    --fail--> reject -> END
```

Given, in `chain.py`:
- `ChainState`: the graph's state, a `TypedDict` with `topic` (the input), `outline`, `article` and `reason`.
- `OUTLINE_PROMPT`, `WRITE_PROMPT`, `MIN_LINES = 3`, `MAX_LINES = 5`.
- `ask(client, model, system, text) -> str`: one model call with that system prompt and one user message; returns the reply's text.
- `write_message(topic, outline)`: the write step's user message, `"Topic: <topic>\n\nOutline:\n<outline>"`.
- `make_reject_node(min_lines, max_lines)`: the "reject" node. It returns `{"reason": "The outline needs <min> to <max> lines starting with '- '."}`.

### 1. `outline_ok(outline, min_lines=MIN_LINES, max_lines=MAX_LINES) -> bool`

The gate, in plain code. Take the outline's non-blank lines, each stripped of surrounding spaces. It passes if there are `min_lines` to `max_lines` of them and **every** one starts with `"- "` (a dash and a space).

| `outline` | Result |
|---|---|
| `"- a\n- b\n- c"` | `True` |
| `"\n  - a\n\n- b  \n- c\n"` | `True` (blank lines ignored, spaces stripped) |
| `"- a\n- b"` | `False` (2 lines) |
| `"- a\nb\n- c"` | `False` (`b` has no dash) |
| `"-a\n- b\n- c"` | `False` (`-a` has no space) |

### 2. `build_chain(client, model, min_lines=MIN_LINES, max_lines=MAX_LINES) -> CompiledStateGraph`

A `StateGraph(ChainState)` with three nodes, compiled:

| Node | What it does | Returns |
|---|---|---|
| `"outline"` | `ask(client, model, OUTLINE_PROMPT, <topic>)` | `{"outline": <the reply>}` |
| `"write"` | `ask(client, model, WRITE_PROMPT, write_message(<topic>, <outline>))` | `{"article": <the reply>}` |
| `"reject"` | given: `make_reject_node(min_lines, max_lines)` | `{"reason": ...}` |

A node returns **only the fields it sets**; LangGraph merges them into the state. The edges: `START -> "outline"`; after `"outline"`, a branch that goes to `"write"` if `outline_ok(<outline>, min_lines, max_lines)`, otherwise to `"reject"`; `"write" -> END` and `"reject" -> END`. List both branch targets when you add the branch, so the graph knows them before it runs.

For example, `build_chain(client, model).invoke({"topic": "Prompt caching"})` returns, after a good outline, `{"topic": "Prompt caching", "outline": "- What a prompt cache is\n...", "article": "..."}`, with no `reason`. After a bad outline it returns `topic`, `outline` and `reason`, and makes no second model call.

**Run** prints the graph as a Mermaid diagram, runs the chain and shows what each node returned as it happened, then runs it again with a gate that wants 6 to 8 lines: the outline is rejected and no article call is made. It makes 3 calls to your model. **Check** replays hand-written responses.
