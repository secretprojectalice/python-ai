---
title: Evaluating agents
tags: [evals, testing, quality]
---
An evaluation, or eval, measures how well an agent does its job on a fixed set of tasks. Without evals, every prompt change is a guess; with them, you can see whether a change made things better or worse.

## Building an eval set

Start small: twenty to fifty realistic tasks drawn from real usage or written to cover important cases, including edge cases and tasks the agent should refuse. Each task needs a way to judge the result.

## Ways to grade

- **Code-based checks:** exact answers, valid JSON, tests that pass, the right tool called with the right input. Cheap, fast and deterministic.
- **Model-based grading:** another model call judges the answer against a rubric. Useful for open-ended answers; check its judgements against human grading on a sample.
- **Human review:** slow and expensive, but the reference for everything else.

## Grade the path as well as the answer

For agents, the final answer is not the whole story. Look at the transcript: how many turns it took, which tools it called, whether it got stuck in a loop, how much it cost. An agent that reaches the right answer in thirty turns may be worse than one that reaches it in five.

## Run evals often

Run the eval set on every significant change: a new prompt, a new model, a new tool. Track scores over time, and add every bug found in production as a new eval case so it cannot quietly return.
