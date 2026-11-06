---
title: Workflows versus agents
tags: [agents, workflows, architecture]
---
Not every LLM application needs an agent. Many useful systems are **workflows**: fixed sequences of model calls and ordinary code, where the programmer, not the model, decides the order of steps.

## Common workflow patterns

- **Prompt chaining:** the output of one call becomes the input of the next, for example outline, then draft, then edit. Code between the steps can check the intermediate results.
- **Routing:** a cheap first call classifies the request, and code sends it to a specialised prompt or model.
- **Parallelisation:** independent subtasks run at the same time, or the same task runs several times and the results are compared or voted on.
- **Orchestrator and workers:** one call splits a task into parts, worker calls handle the parts, and a final call combines them.
- **Evaluator and optimiser:** one call produces an answer, another critiques it, and the loop repeats until the critique passes.

## Choosing between them

Workflows are predictable: you know how many calls happen, what they cost and where they can fail, so they are easier to test and debug. Agents are flexible: they handle tasks whose steps you cannot list in advance.

Many production systems mix the two. A workflow handles the predictable outer structure, and an agent is used inside one step where open-ended exploration is really needed. Starting with the simplest structure that works and adding autonomy only where it pays for itself is the most reliable path.
