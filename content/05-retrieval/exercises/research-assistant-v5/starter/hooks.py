"""Hooks around every tool call (lesson 2.5). Given: you don't need to edit this file.

New in v5: after-hooks see text results only. A list of content blocks (search_result blocks
built by your own code from the library) goes to the model unchanged.
"""

import json
import re
from typing import Any

from tools import (
    AfterHook,
    Approver,
    Ask,
    BeforeHook,
    Decision,
    Deny,
    Modify,
    Tool,
    ToolUse,
    call_tool,
)

# Strings that look like API keys, for example "sk-ant-demo-123" or "tvly-demo-456".
SECRET_PATTERN = re.compile(r"\b(?:sk-ant|tvly)-[A-Za-z0-9_-]+")


def run_with_hooks(
    block: ToolUse,
    tools: dict[str, Tool],
    before: list[BeforeHook],
    after: list[AfterHook],
    approve: Approver,
) -> dict[str, Any]:
    """Run one tool_use block through the hooks and return its tool_result."""
    result: dict[str, Any] = {"type": "tool_result", "tool_use_id": block.id}
    args: dict[str, Any] = block.input
    for hook in before:
        decision = hook(block.name, args)
        if isinstance(decision, Deny):
            return result | {"content": f"Blocked: {decision.reason}", "is_error": True}
        if isinstance(decision, Ask) and not approve(decision.question):
            return result | {
                "content": f"Blocked: the user did not approve. ({decision.question})",
                "is_error": True,
            }
        if isinstance(decision, Modify):
            args = decision.new_input
    content, is_error = call_tool(tools, block.name, args)
    if isinstance(content, str):  # search_result blocks skip the after-hooks
        for hook in after:
            new = hook(block.name, args, content)
            if new is not None:
                content = new
    return result | {"content": content} | ({"is_error": True} if is_error else {})


def make_approve_writes(tools: dict[str, Tool]) -> BeforeHook:
    """A before-hook that asks a human before any tool that isn't read-only."""

    def approve_writes(tool_name: str, tool_input: dict[str, Any]) -> Decision:
        tool = tools.get(tool_name)
        if tool is None or tool.read_only:
            return None
        return Ask(f"Allow {tool_name} with {json.dumps(tool_input)}?")

    return approve_writes


def redact_secrets(tool_name: str, tool_input: dict[str, Any], result: str) -> str | None:
    """An after-hook that replaces every SECRET_PATTERN match with [REDACTED]."""
    redacted = SECRET_PATTERN.sub("[REDACTED]", result)
    return redacted if redacted != result else None
