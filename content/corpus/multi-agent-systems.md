---
title: Multi-agent systems
tags: [multi-agent, architecture, orchestration]
---
A multi-agent system splits work among several agents, each with its own instructions, tools and context. The most common shape is an orchestrator that breaks a task into parts and hands them to worker agents, then combines their results.

## Why split the work

- **Focused context:** each worker sees only what its part requires, instead of one agent carrying everything.
- **Parallelism:** independent parts, such as researching five topics, can run at the same time.
- **Specialisation:** a worker can have a prompt and tool set tuned for one kind of job.

## The costs

Every agent makes its own model calls, so multi-agent systems use many more tokens than a single agent. Coordination is also hard: workers may duplicate effort, miss parts of the task, or return results in incompatible forms. Clear task descriptions for each worker, including the expected output format and limits on effort, matter more than any framework choice.

## Handing over results

Workers should return compact, structured results rather than their full transcripts. The orchestrator's context then stays small, and it can check each result before combining them.

## When to use it

Multi-agent designs pay off for broad tasks that split naturally into independent parts. For tightly connected work, where every step depends on the previous one, a single agent with good tools is usually simpler and cheaper.
