---
id: m2-hooks
title: Hooks around tool calls
minutes: 20
---
# Hooks around tool calls

> **Why this matters for agents:** some rules must hold for **every** tool call: never email without a human's OK, never let an API key reach the model, log everything. A system prompt can only ask the model to follow them. A check inside each tool is easy to forget in the next tool, and impossible for tools you didn't write. A **hook** is a function your loop calls around every tool call. It enforces the rule in one place, whatever the model decides.

## Where hooks sit

```
model asks for a call
   -> before-hooks: allow? deny? ask a human? change the input?
   -> the tool runs
   -> after-hooks: redact? trim? log? replace the result?
   -> tool_result back to the model
```

This isn't the decorator from lesson 0.2. A decorator wraps one function where it's defined. Hooks are registered once in the loop and see every call, including calls to tools you didn't write, such as tools from an MCP server (Module 8).

## Before a call

A before-hook gets the tool name and input, and decides:

- **Carry on** (`None`): this hook has no objection.
- **Deny**, with a reason: the tool doesn't run. The call still needs a `tool_result` (lesson 1.4), so send the reason as an error, for example `Blocked: sending email is disabled in this workspace`. The model can then tell the user or choose another way.
- **Ask** a human: the call waits for a yes or no. Use it for actions that are hard to undo: sending, paying, deleting, publishing. Lesson 2.3's `read_only` flag picks them out: ask before every tool that isn't read-only.
- **Change the input**: fix it instead of refusing it. Cap a `limit`, add a safe default, restrict a search to allowed domains. Return the whole new input, and don't edit the original in place.

With several hooks, order matters. In this course's loop they run one after another: the first deny or "no" stops the call, and a changed input is what the next hook sees. Put cheap, certain checks (deny lists) first and the human question last, so nobody is asked about a call that would be denied anyway.

## After a call

An after-hook gets the result text before the model does:

- **Redact**: replace secrets (API keys, tokens) and personal data. Whatever a tool returns enters the context, then logs and traces. Redact error messages too: they often contain the request that failed.
- **Trim**: cap very long results (the project step after this lesson adds one; Module 3 covers smarter ways).
- **Log or audit**: record who called what, with which input, and what came back.

An after-hook can't undo the call: the email is already sent. Anything that must be prevented belongs in a before-hook.

## Hooks in the Claude Agent SDK

The Claude Agent SDK (the agent loop behind Claude Code, as a library) has the same idea, with the events `PreToolUse` and `PostToolUse`. A hook is an `async` function, registered with a matcher that selects tools by name:

```python
from claude_agent_sdk import ClaudeAgentOptions, HookMatcher

async def protect_env_files(input_data, tool_use_id, context):
    file_path = input_data["tool_input"].get("file_path", "")
    if file_path.endswith(".env"):
        return {"hookSpecificOutput": {
            "hookEventName": input_data["hook_event_name"],
            "permissionDecision": "deny",
            "permissionDecisionReason": "Cannot modify .env files",
        }}
    return {}  # no objection

options = ClaudeAgentOptions(
    hooks={"PreToolUse": [HookMatcher(matcher="Write|Edit", hooks=[protect_env_files])]}
)
```

| This lesson | Agent SDK |
|---|---|
| `None` | return `{}` |
| `Deny(reason)` | `"permissionDecision": "deny"` with `"permissionDecisionReason"` |
| `Ask(question)` | `"permissionDecision": "ask"` |
| `Modify(new_input)` | `"updatedInput"`: the whole new input |
| an after-hook returning new text | `PostToolUse` with `"updatedToolOutput"` |

One difference: the SDK runs all matching hooks for an event **in parallel** and combines their decisions by priority: deny wins over ask, and ask over allow. The result is the same for deny and ask; only chained input changes need one-after-another order.

**Claude Code** itself, the CLI, has hooks too: shell commands configured in `settings.json` for the same events. The call arrives as JSON on the command's input. For `PreToolUse`, exit code `2` blocks the call, and whatever the command printed to stderr becomes the reason Claude sees. Teams use them to block dangerous commands, run a formatter after every edit, or log every tool call.

## Key points

- Hooks enforce rules for every tool call in one place; prompts only ask.
- Before a call: carry on, deny with a reason, ask a human, or change the input. A blocked call still gets an error `tool_result`.
- Ask before tools that aren't read-only; deny lists first, human questions last.
- After a call: redact secrets (in errors too), trim, log. Prevention belongs before the call.
- The Claude Agent SDK's `PreToolUse`/`PostToolUse` hooks and Claude Code's shell hooks work the same way.
