---
title: Planning in agents
tags: [planning, agents, architecture]
---
For short tasks, an agent can decide one step at a time. For longer ones, deciding step by step tends to drift: the agent forgets the overall goal, repeats work or stops too early. Planning gives it a map.

## Plan, then execute

A simple and robust pattern separates the two. First, one model call writes a plan: a numbered list of steps toward the goal. Then the agent executes the steps, one at a time, with tools. The plan is kept in the context or in a notes tool, and each step is marked as done.

## Replanning

Plans meet reality. A search returns nothing, a document contradicts an assumption, a step turns out to be unnecessary. Good planners revisit the plan after each step, or after any surprise, and adjust the remaining steps instead of following the original list blindly.

## Plans as structured data

Asking for the plan as structured output, a list of steps each with a description and a status, makes it easy for code to show progress, enforce limits and resume after a failure. Frameworks for agent workflows often represent the plan and its execution as an explicit graph of steps.

## Choosing the model

Planning benefits more from a strong model than execution does. A common split uses a larger model to write and revise the plan and a smaller, cheaper model to carry out routine steps.
