---
id: m3-context-window
title: What fills the context window
minutes: 15
---
# What fills the context window

> **Why this matters for agents:** the context window is everything the model sees in one call, and an agent fills it a little more with every step. You can't manage what you don't measure: before caching, clearing or compacting anything (lessons 3.2 to 3.4), you need to know which part of the request is big and how close you are to the limit.

## Everything counts

The model has no memory between calls (lesson 1.2), so every request carries the full context. All of it counts toward the window, and toward the input tokens you pay for:

| Part | Where it comes from | How it grows |
|---|---|---|
| System prompt | `system=` | Fixed per session |
| Tool definitions | `tools=`: names, descriptions, schemas | Fixed per session; more tools, more tokens |
| Conversation | `messages=`: questions and answers | A little with every question |
| Tool results | `tool_result` blocks inside `messages` | Fast: a page of a document is hundreds of tokens, and it's sent again on every later call |

In a research agent, tool results usually win by far. The search and read results from Module 2 stay in the history after the model has used them, and every later call pays for them again.

## Measure, don't guess

A rough rule says one token is about four characters of English. It's fine for a back-of-the-envelope estimate, but it's wrong for code, JSON and other languages. Tokenizers differ between model families too: a counter built for another vendor's models, such as OpenAI's `tiktoken`, gives wrong numbers for Claude.

The API counts for you, with the same arguments as `messages.create` (no `max_tokens`):

```python
response = client.messages.count_tokens(
    model="claude-haiku-5-5",
    system=system,
    tools=tools,
    messages=messages,
)
print(response.input_tokens)  # exactly what this request would use as input
```

Counting is **free**, and it has its own rate limit, separate from the one for `messages.create`. Count with the model you will call: token counts are per model.

To leave a part out of a request, don't pass `None` or an empty value; pass `anthropic.omit` (or simply don't pass the argument). The SDK then leaves the field out of the request entirely.

## Which part is big?

`count_tokens` counts a **whole request**; the API has no "count only the tools" option. Two things get in the way of counting a part on its own:

- **Every request needs at least one message**, so you can't send the system prompt or the tools alone.
- **The API adds tokens you never see:** the formatting around every request (whose turn it is, where a message starts), and, when tools are present, instructions that tell the model how to call them.

So measure the **difference**, like weighing flour on a kitchen scale that only works with a bowl on it: weigh the empty bowl, then bowl plus flour, and subtract. Here the bowl is a one-word message:

```
count("Hi")                       =  13    the bowl: one word + the hidden part
count("Hi" + system)              =  22    system   =  22 - 13 =   9
count("Hi" + tools)               = 413    tools    = 413 - 13 = 400
count(system + tools + messages)  = 442    messages = 442 - 9 - 400 = 33
```

The hidden part is in both counts of each subtraction, so it cancels out, however big it is. The tool instructions appear only when tools are present, so they land in the tools part, which is right: you pay for them because you have tools. The parts add up to exactly the real request.

This is a **measuring technique, not an API feature**. Use it as a diagnostic, when a context is too big and you need to know what to shrink. Day to day, an agent counts the whole request before a call and reads `usage` after it. This lesson's exercise builds the split.

## How big is the window?

Claude Haiku 5.5, Sonnet 5.5 and Opus 5.5 have a window of **1,000,000 tokens**; some older models, such as Haiku 4.5, have 200,000. The window holds the input **and** the answer the model writes.

What happens at the limit:

- **The input alone doesn't fit:** the API rejects the request with a 400 `invalid_request_error`, "prompt is too long". Nothing is generated, and an agent that doesn't expect it simply crashes in the middle of a task.
- **The input fits, but the answer runs out of room** (Claude 4.5 models and newer): the API accepts the request, and generation stops when the window is full, with `stop_reason: "model_context_window_exceeded"`. Treat it like `max_tokens` (lesson 1.1): the answer is cut off.

Both are avoidable: count before you call, and keep room for the answer.

## Far below the limit

A million tokens sounds like plenty, but agents shouldn't run close to it, for three reasons:

- **Cost:** every call pays for the whole context again. A 200,000-token context on Haiku 5.5 costs $0.02 in input per call; an agent making 30 calls spends $0.60 on input alone.
- **Speed:** more input takes longer to process before the first word comes back.
- **Quality:** the more there is to read, the easier it is for a detail to get lost. Old, finished tool results are noise for the current step.

So the goal of this module isn't "fit in the window": it's "send what the next step needs, cheaply". Lesson 3.2 makes the repeated parts cheaper with caching; lessons 3.3 and 3.4 take out what's no longer needed.

## Key points

- Everything counts: system prompt, tool definitions, messages and tool results. Tool results usually grow fastest.
- Count with `client.messages.count_tokens` and the same model; it's free. Don't use another vendor's tokenizer.
- Over the window: a 400 "prompt is too long" before anything runs. Out of room while answering: `stop_reason: "model_context_window_exceeded"`, a cut-off answer.
- Check before the call, keep room for the answer, and stay far below the limit: cost, speed and quality all get worse as the context grows.
