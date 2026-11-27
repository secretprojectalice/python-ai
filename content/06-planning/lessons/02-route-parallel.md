---
id: m6-route-parallel
title: "Routing and parallel steps"
minutes: 15
---
# Routing and parallel steps

> **Why this matters for agents:** real inputs differ. A one-line definition and a multi-part comparison shouldn't take the same path or cost the same. Routing picks the path for each input; parallel steps do independent work at the same time. Together they make an agent cheaper and faster without making it dumber.

## 1. Routing: classify, then branch

**Routing** sorts the input first and then sends it to the path built for that kind of input. In a graph, that's a classify node followed by a conditional edge (lesson 6.1):

```
START -> classify --easy--> answer with Haiku
                  --hard--> answer with Sonnet
```

The classifier is a cheap call with structured output (lesson 1.3): the answer is one label from a fixed list, not prose.

**Routing by model** is the most common use. With the catalog prices (per million tokens):

| | Input | Output | One answer: 1,000 in, 300 out |
|---|---|---|---|
| Haiku 5.5 | $0.10 | $0.50 | $0.00025 |
| Sonnet 5.5 | $2.00 | $10.00 | $0.005 (20x) |

If most questions are easy, a classifier that costs a fraction of a cent pays for itself many times over. The risk: a wrong label sends a hard question to the cheap model. So when the label is unclear, send it down the capable path.

## 2. Parallel steps: split, run, merge

Some work splits into independent parts: "compare caching and compaction" needs a search for each. Running them one by one wastes time; running them in parallel doesn't (the post calls this **sectioning**).

In LangGraph, a conditional edge can return a list of **`Send`** objects instead of a node name. Each one starts a branch of a node with its own small input:

```python
def fan_out(state):
    return [Send("search", {"part": part}) for part in state["parts"]]
    # parts = ["prompt caching", "compaction"]  ->  2 search branches, in parallel
```

The number of branches is decided while the graph runs: 2 parts, 2 branches; 4 parts, 4.

This isn't the same as parallel tool calls (lesson 2.3). There, the **model** asked for several tools in one turn. Here, your **graph** decides to run several branches.

## 3. Merging: reducers

Every branch returns `{"found": [...]}` in the same step. By default a state field holds one value, so LangGraph refuses:

```
InvalidUpdateError: At key 'found': Can receive only one value per step.
```

A **reducer** says how to combine updates. `operator.add` adds lists together:

```python
class State(TypedDict, total=False):
    found: Annotated[list[str], operator.add]


# branch 1 returns {"found": ["[caching#0] ..."]}
# branch 2 returns {"found": ["[compaction#1] ..."]}
# state["found"] == ["[caching#0] ...", "[compaction#1] ..."]
```

The node after the branches (`search -> answer`) runs **once**, when all of them have finished.

## 4. When not to

Both patterns cost something:

- **Routing** adds a call to every input, and a wrong label costs quality. If nearly every input is hard, skip the router.
- **Parallel branches** each make their own calls. Three branches make three searches, and their notes make the final prompt longer.

Measure, as in lesson 5.3: count the calls and the cost per kind of input before and after.

## Key points

- Routing: a cheap classifier with a fixed set of labels, then a conditional edge. Route by model to pay for the capable one only when needed; when unsure, take the capable path.
- Parallel steps: a conditional edge returns `Send` objects, one branch per part, decided at run time.
- A reducer (`Annotated[list, operator.add]`) merges what parallel branches write; without one, LangGraph refuses.
- The node after the branches runs once, after all of them.
- Both add calls: measure the cost per kind of input.
