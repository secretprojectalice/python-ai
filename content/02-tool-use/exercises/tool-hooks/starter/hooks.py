"""Run every tool call through before- and after-hooks, plus two hooks of your own."""

import json  # noqa: F401  (for make_approve_writes)
import re
from typing import Any

from toolkit import (  # noqa: F401  (all of these are for your code)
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

# Given: strings that look like API keys, for example "sk-ant-demo-123" or "tvly-demo-456".
SECRET_PATTERN = re.compile(r"\b(?:sk-ant|tvly)-[A-Za-z0-9_-]+")


def run_with_hooks(
    block: ToolUse,
    tools: dict[str, Tool],
    before: list[BeforeHook],
    after: list[AfterHook],
    approve: Approver,
) -> dict[str, Any]:
    """Run one tool_use block through the hooks and return its tool_result."""
    # TODO: see the task: the before-hooks in order (Deny, Ask, Modify or None), then the
    # tool with call_tool, then the after-hooks in order. Return the tool_result dict.
    raise NotImplementedError


def make_approve_writes(tools: dict[str, Tool]) -> BeforeHook:
    """A before-hook that asks a human before any tool that isn't read-only."""
    # TODO: return a function (tool_name, tool_input) -> Decision. See the task for the
    # exact question.
    raise NotImplementedError


def redact_secrets(tool_name: str, tool_input: dict[str, Any], result: str) -> str | None:
    """An after-hook that replaces every SECRET_PATTERN match with [REDACTED]."""
    # TODO: return the new text, or None when there was nothing to redact.
    raise NotImplementedError
