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
        # TODO: as in lesson 1.1, from self.input_tokens and self.output_tokens.
        raise NotImplementedError

    def ask(self, question: str) -> Reply:
        """Answer one question within the session, using tools as needed."""
        # TODO: add the question to the session history and run the agent loop from
        #       lesson 1.4 (with the system prompt). Check the budget before every model
        #       call, count every call's usage, and on any failure roll the history back
        #       to where it was before this question (see the task).
        raise NotImplementedError
