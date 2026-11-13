"""What fills the context window: measure each part of a request with count_tokens."""

from dataclasses import dataclass
from typing import Any

import anthropic

# Given: context window sizes in tokens, per model.
CONTEXT_WINDOW = {
    "claude-haiku-5-5": 1_000_000,
    "claude-sonnet-5-5": 1_000_000,
    "claude-opus-5-5": 1_000_000,
}

# Given: the one-word message each part is measured next to.
PROBE = [{"role": "user", "content": "Hi"}]


class ContextFullError(Exception):
    """The request would not leave enough room in the window for the answer."""


@dataclass
class ContextReport:
    """Tokens per part of one request."""

    system: int
    tools: int
    messages: int

    @property
    def total(self) -> int:
        return self.system + self.tools + self.messages


def count_tokens(
    client: anthropic.Anthropic,
    model: str,
    messages: list[dict[str, Any]],
    *,
    system: str = "",
    tools: list[dict[str, Any]] | None = None,
) -> int:
    # TODO: count the request's input tokens with client.messages.count_tokens and return
    # them. Send only the parts that are present: anthropic.omit for an empty system
    # prompt and for no tools.
    raise NotImplementedError


def context_report(
    client: anthropic.Anthropic,
    model: str,
    messages: list[dict[str, Any]],
    *,
    system: str = "",
    tools: list[dict[str, Any]] | None = None,
) -> ContextReport:
    # TODO: split the request's tokens into system, tools and messages (see the task).
    raise NotImplementedError


def ensure_room(report: ContextReport, window: int, reserve: int) -> None:
    # TODO: raise ContextFullError (message in the task) when report.total + reserve
    # is more than window. Otherwise do nothing.
    raise NotImplementedError
