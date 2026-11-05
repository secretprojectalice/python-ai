---
id: m1
order: 1
title: The LLM API and the agent loop
summary: Call Claude from Python, hold a conversation, control the output, and write the loop that turns a model into an agent. Ends with version 1 of your Research Assistant.
---
Every agent framework is built on the same few things: a call to the model, a conversation history, and a loop that lets the model use tools until the task is done. In this module you write all of them by hand with the Anthropic SDK, so that later, when LangGraph or MCP does it for you, you know exactly what's happening underneath.
