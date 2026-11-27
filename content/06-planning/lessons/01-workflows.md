---
id: m6-workflows
title: "Workflows vs agents, and your first graph"
minutes: 15
---
# Workflows vs agents, and your first graph

> **Why this matters for agents:** not every LLM system should be an agent. When you know the steps in advance, fixing them in code is cheaper, faster to debug and easier to test than letting the model decide. This lesson draws that line and builds the simplest fixed sequence of steps as a graph.

## 1. Who decides the next step?

Anthropic's "Building effective agents" draws the line like this:

- **Workflows** are "systems where LLMs and tools are orchestrated through predefined code paths".
- **Agents** are "systems where LLMs dynamically direct their own processes and tool usage".

```
workflow:  your code says  outline -> check -> write         (always these steps)
agent:     the model says  search ... read ... search ... answer   (it decides as it goes)
```

Your Research Assistant is an agent: the loop from lesson 1.4 lets the model pick the next tool. Writing an article from an outline is a workflow: the steps never change.

The post's advice: find "the simplest solution possible, and only increasing complexity when needed". Use a workflow when the steps are known; it's predictable and each step can be tested on its own. Use an agent when the steps depend on what the model finds along the way.

## 2. A graph: state, nodes, edges

LangGraph runs a workflow (or an agent) as a graph:

- **State:** a `TypedDict` that every node reads and updates.
- **Node:** a plain function. It gets the state and returns **only the fields it changes**; LangGraph merges them in.
- **Edge:** which node runs next. `START` and `END` mark where the graph begins and stops.

```python
class State(TypedDict, total=False):
    topic: str
    outline: str


def outline(state: State) -> State:
    return {"outline": f"- {state['topic']}"}  # only the new field


graph = StateGraph(State)
graph.add_node("outline", outline)
graph.add_edge(START, "outline")
graph.add_edge("outline", END)
app = graph.compile()

app.invoke({"topic": "caching"})
# {"topic": "caching", "outline": "- caching"}
```

`total=False` makes every key optional, because the state fills up as the graph runs: it starts with only `topic`, and each node returns only its own fields.

`compile()` checks the graph (every node reachable, every edge pointing somewhere) and returns something you can `invoke` with the starting state. It returns the final state.

Inside a node you can do anything, including calling the Anthropic SDK exactly as in Modules 1 to 5. LangGraph doesn't replace the API calls; it organizes them.

## 3. Prompt chaining with a gate

**Prompt chaining** splits a task into steps, each model call working on the previous one's output. Each call gets an easier job, so it's more accurate, at the cost of time.

Between steps you can add a **gate**: a check in plain code. It costs nothing and stops a bad intermediate result before you pay for the next call. The post's own example: write an outline, check that it meets the criteria, then write the document.

```
START -> outline -> gate --pass--> write  -> END
                         --fail--> reject -> END
```

A branch is a **conditional edge**: a function that reads the state and returns the name of the next node.

```python
def gate(state: State) -> str:
    return "write" if outline_ok(state["outline"]) else "reject"


graph.add_conditional_edges("outline", gate, ["write", "reject"])
```

The list names the possible targets, so LangGraph can draw and check the graph before it runs.

## 4. Why a graph and not three function calls?

For this chain, a plain function would do the same:

```python
outline = ask(...)
article = ask(...) if outline_ok(outline) else None
```

That's fine, and for three fixed steps it's the simpler choice. A graph earns its place when you need what a plain function doesn't give you:

- **You can see the structure.** `app.get_graph().draw_mermaid()` draws it, and `app.stream(...)` shows each node's update as it happens.
- **It branches and loops** without nested `if`s and `while`s (lessons 6.2 and 6.4).
- **It can pause and resume** at any node, for example to wait for a human to approve a plan (lesson 6.3).

## Key points

- Workflow: your code fixes the steps. Agent: the model chooses them. Start with the simplest one that works.
- A LangGraph graph is a state, nodes that return only the fields they change, and edges.
- Prompt chaining makes each call easier; a gate in code stops a bad step before the next call.
- A conditional edge is a function that returns the next node's name.
- For a few fixed steps, a plain function is fine. The graph pays off with branches, loops and pauses.
