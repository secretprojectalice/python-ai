---
title: Prompt caching
tags: [cost, context, performance]
---
Agents send almost the same prompt over and over: the same system prompt, the same tool definitions and a history that only grows at the end. Prompt caching lets the provider reuse the work it already did for that unchanged beginning.

## How it works

You mark a point in the prompt as cacheable. On the first call the provider processes the prompt as usual and stores the state up to that point. On later calls that start with exactly the same content, it reads the stored state instead of processing it again. Cached input is billed at a fraction of the normal input price, and responses start faster.

## Prefix matching is exact

The cache matches the beginning of the prompt byte for byte. Anything that changes early in the prompt, such as a timestamp in the system prompt, tools listed in a different order or an edited earlier message, breaks the match for everything after it. Put stable content first and changing content last.

## Fits the agent loop

Because the history only grows at the end, each turn can reuse the cache from the previous one and pay full price only for the new messages. For long-running agents with large tool sets, caching is often the single biggest cost reduction.

## Things to watch

Caches expire after a period without use, and writing to the cache can cost a little more than a normal call. Check the usage fields of each response, which report cached and uncached input tokens separately, to confirm the cache is actually being hit.
