"""Research Assistant v4: v3 plus long-term memory that survives compaction, and memory
writes that happen only when a question succeeds."""

from dataclasses import dataclass, field
from datetime import date
from pathlib import Path
from typing import Any

from anthropic import Anthropic

from citations import CITATION_RULE, check_citations
from context import SUMMARY_HEADER, call_cost, clear_old_results, context_size, summarize
from extract import MemoryOp
from memory import (
    MEMORY_REASON,
    MEMORY_RULE,
    MEMORY_TOOLS,
    memory_index,
    memory_tools,
    safe_path,
)
from rules import apply_ops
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


@dataclass
class Reply:
    text: str  # the final answer's text
    turns: int  # model calls this question took
    sources: list[str] = field(default_factory=list)  # cited and read in this session
    unverified: list[str] = field(default_factory=list)  # cited but never read
    cost_usd: float = 0.0  # what this question cost, a compaction before it included
    memory_log: list[str] = field(default_factory=list)  # what happened to its memory writes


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
        clear_at: int = 50_000,
        keep_last: int = 3,
        compact_at: int = 100_000,
        memory_root: Path = Path("memory"),
    ) -> None:
        self.client = client
        self.model = model
        self.tools = {tool.name: tool for tool in tools}
        self.system = [
            {
                "type": "text",
                "text": system + "\n\n" + MEMORY_RULE,
                "cache_control": {"type": "ephemeral"},
            }
        ]
        self.max_turns = max_turns
        self.max_tokens = max_tokens
        self.budget_usd = budget_usd
        self.messages: list[dict[str, Any]] = []  # the whole session
        self.before = before or []
        self.after = after or []
        self.approve = approve
        self.read_ids: set[str] = set()  # documents read_document returned in this session
        self.clear_at = clear_at
        self.keep_last = keep_last
        self.compact_at = compact_at
        self.last_context = 0  # context_size of the latest model call
        self.summary = ""  # the latest compaction's summary
        self.spent_usd = 0.0
        self.memory_root = memory_root
        for tool in memory_tools(memory_root, write=self._queue_write, delete=self._queue_delete):
            self.tools[tool.name] = tool
        self.pending: list[MemoryOp] = []  # memory writes of the current question
        self.read_outside = False  # has the current question read a non-memory tool result?

    @property
    def cost_usd(self) -> float:
        """What the session has cost so far, cached tokens and summary calls included."""
        return self.spent_usd

    def ask(self, question: str) -> Reply:
        """Answer one question within the session, using tools as needed."""
        spent_before = self.spent_usd
        if self.messages and self.last_context > self.compact_at:
            specs = [tool.spec() for tool in self.tools.values()]
            self.summary, usage = summarize(
                self.client, self.model, self.system, specs, self.messages
            )
            self.spent_usd += call_cost(self.model, usage)
            self.messages = []
        if not self.messages:  # a new session, or the first question after a compaction
            parts = [memory_index(self.memory_root)]
            if self.summary:
                parts.append(f"{SUMMARY_HEADER}\n{self.summary}")
            question = "\n\n".join([*parts, question])
        snapshot, read_before = list(self.messages), set(self.read_ids)
        self.pending, self.read_outside = [], False
        self.messages.append({"role": "user", "content": question})
        try:
            reply = self._loop()
        except BaseException:
            self.messages = snapshot  # a failed question leaves no trace in the history
            self.read_ids = read_before  # ...and the documents it read are gone with it
            self.pending = []  # ...and its memory writes never happen
            raise
        reply.memory_log = apply_ops(self.memory_root, self.pending, date.today(), self.approve)
        self.pending = []
        reply.cost_usd = self.spent_usd - spent_before
        return reply

    def _queue_write(self, path: str, text: str) -> str:
        file = safe_path(self.memory_root, path)  # a bad path is an error for the model now
        return self._queue("update" if file.exists() else "add", path, text)

    def _queue_delete(self, path: str) -> str:
        safe_path(self.memory_root, path)
        return self._queue("delete", path, "")

    def _queue(self, action: str, path: str, text: str) -> str:
        source = "tool" if self.read_outside else "user"
        self.pending.append(
            MemoryOp(action=action, path=path, text=text, source=source, reason=MEMORY_REASON)  # type: ignore[arg-type]
        )
        return f"Queued: {action} {path}. It is saved when this answer is done."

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
                system=self.system,  # type: ignore[arg-type]
                tools=specs,  # type: ignore[arg-type]
                messages=self.messages,  # type: ignore[arg-type]
                cache_control={"type": "ephemeral"},
            )
            self.spent_usd += call_cost(self.model, response.usage)
            self.last_context = context_size(response.usage)
            self.messages.append(
                {"role": "assistant", "content": [block.to_dict() for block in response.content]}
            )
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
                    if block.name not in MEMORY_TOOLS:
                        self.read_outside = True
                    results.append(result)
            self.messages.append({"role": "user", "content": results})
            if self.last_context > self.clear_at:
                self.messages = clear_old_results(self.messages, self.keep_last)
        raise AgentError(f"no final answer after {self.max_turns} turns")
