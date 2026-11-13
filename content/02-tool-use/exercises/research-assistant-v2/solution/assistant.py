"""Research Assistant v2: v1 plus search and reading, hooks on every call, checked citations."""

from dataclasses import dataclass, field
from typing import Any

from anthropic import Anthropic

from citations import CITATION_RULE, check_citations
from hooks import run_with_hooks
from tools import AfterHook, Approver, BeforeHook, Tool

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
    sources: list[str] = field(default_factory=list)  # cited and read in this session
    unverified: list[str] = field(default_factory=list)  # cited but never read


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
        system: str = SYSTEM_PROMPT + "\n\n" + CITATION_RULE,
        max_turns: int = 8,
        max_tokens: int = 2000,
        budget_usd: float = 0.05,
        before: list[BeforeHook] | None = None,
        after: list[AfterHook] | None = None,
        approve: Approver = lambda question: False,  # no human: anything a hook asks is denied
    ) -> None:
        self.client = client
        self.model = model
        self.tools = {tool.name: tool for tool in tools}
        self.system = system
        self.max_turns = max_turns
        self.max_tokens = max_tokens
        self.budget_usd = budget_usd
        self.messages: list[dict[str, Any]] = []  # the whole session
        self.before = before or []
        self.after = after or []
        self.approve = approve
        self.read_ids: set[str] = set()  # documents read_document returned in this session
        self.input_tokens = 0
        self.output_tokens = 0

    @property
    def cost_usd(self) -> float:
        """What the session has cost so far, from PRICES."""
        input_price, output_price = PRICES[self.model]
        return (self.input_tokens * input_price + self.output_tokens * output_price) / 1_000_000

    def ask(self, question: str) -> Reply:
        """Answer one question within the session, using tools as needed."""
        checkpoint, read_before = len(self.messages), set(self.read_ids)
        self.messages.append({"role": "user", "content": question})
        try:
            return self._loop()
        except BaseException:
            del self.messages[checkpoint:]  # a failed question leaves no trace in the history
            self.read_ids = read_before  # ...and the documents it read are gone with it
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
                sources, unverified = check_citations(text, self.read_ids)
                return Reply(text=text, turns=turn, sources=sources, unverified=unverified)
            results = []
            for block in response.content:
                if block.type == "tool_use":
                    result = run_with_hooks(
                        block, self.tools, self.before, self.after, self.approve
                    )
                    if block.name == "read_document" and not result.get("is_error"):
                        self.read_ids.add(str(block.input["doc_id"]))
                    results.append(result)
            self.messages.append({"role": "user", "content": results})
        raise AgentError(f"no final answer after {self.max_turns} turns")
