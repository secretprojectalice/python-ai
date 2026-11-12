---
id: m2-tool-hooks
lesson: m2-hooks
title: Hooks around every tool call
timeout_s: 120
hints:
  - "run_with_hooks: keep `args = block.input`. In the loop over `before`: `decision = hook(block.name, args)`, then check `isinstance(decision, Deny)`, `Ask` and `Modify` (`args = decision.new_input`). After the loop: `content, is_error = call_tool(tools, block.name, args)`, then the loop over `after`."
  - "Build the result as `{\"type\": \"tool_result\", \"tool_use_id\": block.id, \"content\": content}` and add `\"is_error\": True` only when there is an error. The two Blocked results are always errors."
  - "make_approve_writes returns an inner function: `def approve_writes(tool_name, tool_input): ...` then `return approve_writes`. Inside, `tool = tools.get(tool_name)`; return `None` when `tool is None or tool.read_only`, otherwise `Ask(...)` with `json.dumps(tool_input)`."
---
A hook is a function the loop calls around **every** tool call. A before-hook can stop a call, ask a human first, or change its input. An after-hook can change the result before the model sees it. Policy lives in one place, for every tool, instead of in each tool or in the prompt.

Edit **`hooks.py`**. Given in `toolkit.py`: `Tool` (with `read_only`), `call_tool(tools, name, args)`, which returns `(content, is_error)` and never raises, and the three decisions a before-hook can return:

| Return | Meaning |
|---|---|
| `None` | No objection, carry on |
| `Deny(reason)` | Don't run the tool |
| `Ask(question)` | Run it only if a human approves |
| `Modify(new_input)` | Run it with this input instead (the whole input) |

A before-hook is called as `hook(tool_name, tool_input)`. An after-hook is called as `hook(tool_name, tool_input, result_text)` and returns the new text, or `None` to keep it. `approve(question)` returns `True` if the human said yes.

### `run_with_hooks(block, tools, before, after, approve) -> dict`

1. Start with `args = block.input`, and call each hook in `before`, **in order**, with `(block.name, args)`:
   - `None`: go on to the next hook.
   - `Modify(new_input)`: `args` becomes `new_input`; the next hooks, the tool and the after-hooks all get it. Don't change `block.input` itself.
   - `Deny(reason)`: stop here. Return an error result with the content `Blocked: <reason>`.
   - `Ask(question)`: call `approve(question)`. If it returns `True`, go on to the next hook. If `False`, stop here and return an error result with the content `Blocked: the user did not approve. (<question>)`.

   After a stop, nothing else runs: no more before-hooks, no tool, no after-hooks.
2. Run the tool: `content, is_error = call_tool(tools, block.name, args)`.
3. Call each hook in `after`, **in order**, with `(block.name, args, content)`. If it returns text, that becomes `content` for the next hook and the result. After-hooks run on error results too (an error message can leak a secret), and they don't change `is_error`.
4. Return the `tool_result`, with `"is_error": True` only for errors:

```python
{
    "type": "tool_result",
    "tool_use_id": "toolu_01",
    "content": "Blocked: searching is off today",
    "is_error": True,
}
```

### `make_approve_writes(tools) -> before-hook`

Return a before-hook that asks before every tool with `read_only=False`, and returns `None` for read-only tools and for names not in `tools`. The question is `Allow <name> with <input as JSON>?`, with the input written by `json.dumps(tool_input)`:

```
Allow save_note with {"text": "MemGPT pages memory like an OS."}?
```

### `redact_secrets(tool_name, tool_input, result) -> str | None`

An after-hook. Replace every match of the given `SECRET_PATTERN` in `result` with `[REDACTED]`, and return the new text. Return `None` if there was nothing to replace.

```
"fetched with key sk-ant-demo-123, please rotate."  ->  "fetched with key [REDACTED], please rotate."
```

**Run** asks a real agent to find a paper about memory, save a note and email it. The hooks are `cap_search_limit` (given, changes the input), your `make_approve_writes`, your `redact_secrets` and `log_call` (given, prints). No human can answer in the sandbox, so a fixed policy approves notes and denies email. One paper contains a leaked key; watch it get redacted. **Check** tests your three functions with fake tools; no model calls.
