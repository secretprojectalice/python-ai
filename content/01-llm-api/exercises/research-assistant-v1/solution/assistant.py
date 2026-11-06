"""Research Assistant v1: a session-long conversation, an agent loop, a turn cap and a budget."""

from dataclasses import dataclass
from typing import Any

from anthropic import Anthropic

from tools import Tool

SYSTEM_PROMPT = (
    "You are a research assistant helping a software engineer learn about AI agents. "
    "Answer accurately and concisely, in at most five sentences unless asked for more, "
    "because answers are read in a terminal. If you are not sure about something, say so "
    "instead of guessing: the user relies on your answers for their own work. Save findings "
    "with save_note when the user asks you to remember something, and read the notebook "
    "with list_notes before answering questions about earlier findings."
)

# USD per million tokens: (input, output)
PRICES: dict[str, tuple[float, float]] = {
    "claude-haiku-5-5": (0.10, 0.50),
    "claude-sonnet-5-5": (2.00, 10.00),
    "claude-opus-5-5": (4.00, 20.00),
}


@dataclass
class Reply:
    text: str  # the final answer's text
    turns: int  # model calls this question took


class AgentError(Exception):
    """The question was not answered within max_turns model calls."""


class BudgetExceededError(Exception):
    """The session has spent its budget."""


class ResearchAssistant:
    def __init__(
        self,
        client: Anthropic,
        *,
        model: str,
        tools: list[Tool],
        system: str = SYSTEM_PROMPT,
        max_turns: int = 8,
        max_tokens: int = 2000,
        budget_usd: float = 0.05,
    ) -> None:
        self.client = client
        self.model = model
        self.tools = {tool.name: tool for tool in tools}
        self.system = system
        self.max_turns = max_turns
        self.max_tokens = max_tokens
        self.budget_usd = budget_usd
        self.messages: list[dict[str, Any]] = []  # the whole session
        self.input_tokens = 0
        self.output_tokens = 0

    @property
    def cost_usd(self) -> float:
        """What the session has cost so far, from PRICES."""
        input_price, output_price = PRICES[self.model]
        return (self.input_tokens * input_price + self.output_tokens * output_price) / 1_000_000

    def ask(self, question: str) -> Reply:
        """Answer one question within the session, using tools as needed."""
        checkpoint = len(self.messages)
        self.messages.append({"role": "user", "content": question})
        try:
            return self._loop()
        except BaseException:
            del self.messages[checkpoint:]  # a failed question leaves no trace in the history
            raise

    def _loop(self) -> Reply:
        specs = [tool.spec() for tool in self.tools.values()]
        for turn in range(1, self.max_turns + 1):
            if self.cost_usd >= self.budget_usd:
                raise BudgetExceededError(
                    f"spent ${self.cost_usd:.4f} of the ${self.budget_usd:.4f} budget"
                )
            response = self.client.messages.create(
                model=self.model,
                max_tokens=self.max_tokens,
                system=self.system,
                tools=specs,  # type: ignore[arg-type]
                messages=self.messages,  # type: ignore[arg-type]
            )
            self.input_tokens += response.usage.input_tokens
            self.output_tokens += response.usage.output_tokens
            self.messages.append({"role": "assistant", "content": response.content})
            if response.stop_reason != "tool_use":
                text = "".join(block.text for block in response.content if block.type == "text")
                return Reply(text=text, turns=turn)
            results = [
                self._run_tool(block.id, block.name, block.input)
                for block in response.content
                if block.type == "tool_use"
            ]
            self.messages.append({"role": "user", "content": results})
        raise AgentError(f"no final answer after {self.max_turns} turns")

    def _run_tool(self, tool_use_id: str, name: str, args: Any) -> dict[str, Any]:
        result: dict[str, Any] = {"type": "tool_result", "tool_use_id": tool_use_id}
        if name not in self.tools:
            return result | {"content": f"Error: unknown tool '{name}'", "is_error": True}
        try:
            return result | {"content": str(self.tools[name].fn(**args))}
        except Exception as e:
            return result | {"content": f"Error: {type(e).__name__}: {e}", "is_error": True}
