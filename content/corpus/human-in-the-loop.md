---
title: Humans in the loop and tool hooks
tags: [tools, safety, hooks, approval]
---
An agent that can send emails, change records or spend money should not always act on its own. The usual way to add oversight is to wrap every tool call with code that runs **before** and **after** it.

## Before the call

A before-hook sees the tool name and input and can:

- **allow** the call unchanged;
- **block** it, returning an explanation to the model instead ("deleting files is not allowed in this session");
- **ask a human** to approve it, pausing the run until someone answers;
- **fix the input**, for example by clamping a limit or normalising a path.

Approval works best when it is reserved for actions that are hard to undo. Asking for every read-only search trains people to click "yes" without looking.

## After the call

An after-hook sees the result and can trim it, remove secrets or personal data, log it for auditing, or count how often each tool is used.

## Hooks in frameworks

Agent frameworks expose the same idea under their own names. The Claude Agent SDK and Claude Code, for example, call them `PreToolUse` and `PostToolUse` hooks. In a loop you write yourself, they are simply two functions you call around each tool execution.

## Design for refusal

When a hook blocks a call, the model needs to know why and what it may do instead. A blocked call is a tool result like any other, and a clear one lets the agent continue with a safer plan rather than retrying the same action.
