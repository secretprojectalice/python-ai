---
title: The agent loop
tags: [agents, loop, tools]
---
Every agent, however elaborate, comes down to one loop. Send the conversation and the tool definitions to the model. If the response asks for tools, run them, append their results to the conversation and call the model again. If it does not, the model has finished and its text is the answer.

## One turn, step by step

1. The model receives the messages so far plus a list of tools, each with a name, a description and a JSON schema for its input.
2. It replies with text, tool requests, or both. A tool request carries an id, the tool name and the input.
3. Your code runs each requested tool and sends back one result per request, matched by id. A failed tool still gets a result, marked as an error, so the model can react.
4. The model reads the results and either requests more tools or writes a final answer.

The stop reason tells you which case you are in: a tool-use stop means "run my tools and come back", an end-of-turn stop means "I am done".

## Always cap the loop

A model can get stuck: calling the same tool with the same input, or wandering between tools without converging. Production loops therefore stop after a maximum number of turns, a token budget or a cost budget, and report clearly that the limit was reached instead of failing silently.

## Keep the transcript intact

The model has no memory between calls; the conversation you send is all it knows. Append the assistant's response exactly as you received it, including its tool requests, before appending the tool results. Dropping or reordering blocks confuses the model and is often rejected by the API.
