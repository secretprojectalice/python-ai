---
title: Observability and tracing
tags: [observability, debugging, cost]
---
When an agent gives a wrong answer, the final output rarely tells you why. Was the search query poor? Did a tool fail silently? Did the model ignore a result? Tracing records every step of a run so you can find out.

## What a trace contains

A trace is a timeline of one run. Typical entries are each model call (input, output, stop reason, token counts, latency, cost), each tool call (name, input, result, duration, errors), and any retries, hooks or guardrail decisions. Nested spans show which calls belong to which step.

## Using traces

- **Debugging:** read the trace of a failed run step by step and find where it went wrong.
- **Cost control:** add up tokens and cost per run, per user and per feature; find the steps that dominate.
- **Performance:** spot slow tools and turns that could run in parallel.
- **Evaluation:** turn interesting traces into eval cases.

## Privacy

Traces contain user input, tool results and sometimes personal data. Never record API keys or other secrets, mask sensitive fields, limit who can read traces, and delete them after a fixed period.

## Start early

Adding tracing on the first day costs little, and retrofitting it later is painful. Even a simple log line per model call and tool call, with timing and token counts, answers most early questions.
