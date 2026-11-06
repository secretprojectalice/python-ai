---
title: What is an AI agent?
tags: [agents, basics]
---
An AI agent is a program in which a language model decides what to do next. A plain LLM call maps one input to one output. An agent runs in a loop: the model looks at the goal and everything that has happened so far, chooses an action (usually a tool call), sees the result, and chooses again, until it decides the goal is met.

## The three ingredients

- **A model** that reasons about the goal and picks actions.
- **Tools** that let it act on the world: search the web, read a file, query a database, send a message.
- **A loop** in ordinary code that runs the tools the model asks for and feeds the results back.

Everything else, such as memory, planning or multiple cooperating agents, is built on top of these three.

## What makes it an agent

The defining property is that the **model controls the flow**. In a fixed pipeline, the programmer decides that step B always follows step A. In an agent, the model decides whether to search again, read a different document, or stop and answer. That flexibility is what lets agents handle open-ended tasks, and it is also why they are harder to test, slower and more expensive than a single call.

## When not to build one

If you can write the steps down in advance, a fixed workflow is usually cheaper, faster and more predictable. Reach for an agent when the number and order of steps genuinely depend on what the model discovers along the way: research questions, debugging, multi-step data gathering.

A useful rule of thumb: start with a single call, move to a workflow when one call is not enough, and move to an agent only when the workflow keeps needing branches you cannot predict.
