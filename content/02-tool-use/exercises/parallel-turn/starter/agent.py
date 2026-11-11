"""An async agent loop that runs each turn's tool calls with your scheduler.

Given: you don't need to edit this file. It prints the batches of every turn and how long
the turn's tools took.
"""

import json
import time
from dataclasses import dataclass
from typing import Any

from anthropic import AsyncAnthropic

from scheduler import plan_batches, run_turn
from toolkit import Tool

SYSTEM = "When several tool calls don't depend on each other, make them in the same response."


@dataclass
class AgentResult:
    text: str
    turns: int


class AgentError(Exception):
    """The agent did not finish within its turn limit."""


async def run_agent(
    client: AsyncAnthropic,
    task: str,
    tools: dict[str, Tool],
    *,
    model: str,
    max_turns: int = 8,
    max_tokens: int = 2000,
) -> AgentResult:
    messages: list[dict[str, Any]] = [{"role": "user", "content": task}]
    for turn in range(1, max_turns + 1):
        response = await client.messages.create(
            model=model,
            max_tokens=max_tokens,
            system=SYSTEM,
            tools=[t.spec() for t in tools.values()],  # type: ignore[misc]
            messages=messages,  # type: ignore[arg-type]
        )
        messages.append({"role": "assistant", "content": response.content})
        if response.stop_reason != "tool_use":
            text = "".join(block.text for block in response.content if block.type == "text")
            return AgentResult(text=text, turns=turn)

        blocks = [block for block in response.content if block.type == "tool_use"]
        plan = " then ".join(
            "[" + ", ".join(_label(b.name, tools) for b in batch) + "]"
            for batch in plan_batches(blocks, tools)
        )
        print(f"Turn {turn}: {len(blocks)} tool call(s), batches {plan}")
        start = time.perf_counter()
        results = await run_turn(blocks, tools)
        print(f"  tools took {time.perf_counter() - start:.1f}s")
        for block, result in zip(blocks, results, strict=True):
            text = str(result["content"]).replace("\n", " | ")
            text = text if len(text) <= 160 else text[:160] + "..."
            error = "ERROR " if result.get("is_error") else ""
            print(f"  {block.name}({json.dumps(block.input)})\n    -> {error}{text}")
        messages.append({"role": "user", "content": results})
    raise AgentError(f"no final answer after {max_turns} turns")


def _label(name: str, tools: dict[str, Tool]) -> str:
    tool = tools.get(name)
    return f"{name} {'W' if tool and not tool.read_only else 'R'}"
