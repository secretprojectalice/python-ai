"""The agent loop, with every tool call going through your run_with_hooks.

Given: you don't need to edit this file.
"""

import json
from dataclasses import dataclass
from typing import Any

from anthropic import Anthropic

from hooks import run_with_hooks
from toolkit import AfterHook, Approver, BeforeHook, Tool


@dataclass
class AgentResult:
    text: str
    turns: int


class AgentError(Exception):
    """The agent did not finish within its turn limit."""


def run_agent(
    client: Anthropic,
    task: str,
    tools: dict[str, Tool],
    *,
    model: str,
    before: list[BeforeHook],
    after: list[AfterHook],
    approve: Approver,
    max_turns: int = 8,
) -> AgentResult:
    messages: list[dict[str, Any]] = [{"role": "user", "content": task}]
    for turn in range(1, max_turns + 1):
        response = client.messages.create(
            model=model,
            max_tokens=2000,
            tools=[t.spec() for t in tools.values()],  # type: ignore[misc]
            messages=messages,  # type: ignore[arg-type]
        )
        messages.append({"role": "assistant", "content": response.content})
        if response.stop_reason != "tool_use":
            text = "".join(block.text for block in response.content if block.type == "text")
            return AgentResult(text=text, turns=turn)
        results = []
        for block in response.content:
            if block.type == "tool_use":
                print(f"  [tool]   {block.name}({json.dumps(block.input)})")
                result = run_with_hooks(block, tools, before, after, approve)
                if result.get("is_error"):
                    print(f"  [error]  {result['content']}")
                results.append(result)
        messages.append({"role": "user", "content": results})
    raise AgentError(f"no final answer after {max_turns} turns")
