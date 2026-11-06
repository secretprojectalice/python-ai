---
title: Parallel tool calls
tags: [tools, async, performance]
---
A model can request several tools in one response. Asked to compare the weather in three cities, it may emit three forecast calls at once instead of one per turn. Handling those calls well saves both time and model turns.

## Run independent calls concurrently

If the calls do not depend on each other, run them at the same time. With asyncio, start one task per call and wait for all of them; three one-second calls then take about one second instead of three. Slow I/O, such as HTTP requests and database queries, benefits most.

## Keep results matched and complete

Each result must carry the id of the request it answers, and every request needs exactly one result, including the ones that failed. Return them in a single message. Sending some results and leaving others out leaves the conversation in an invalid state.

## Put a timeout on every call

One stuck call should not hold up the whole turn. Give each call a timeout, and when it fires, return an error result such as "Timed out after 10 s; try a narrower query" so the model can adapt.

## When not to parallelise

Calls that change state can conflict when run together: two writes to the same file, or a payment and a refund. Tools with side effects may need to run one at a time, in the order the model gave them. The same goes for tools that share a rate-limited API, where a small concurrency limit is safer than an unlimited burst.
