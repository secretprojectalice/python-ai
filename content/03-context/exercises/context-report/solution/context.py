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
    response = client.messages.count_tokens(
        model=model,
        messages=messages,
        system=system or anthropic.omit,
        tools=tools or anthropic.omit,
    )
    return response.input_tokens


def context_report(
    client: anthropic.Anthropic,
    model: str,
    messages: list[dict[str, Any]],
    *,
    system: str = "",
    tools: list[dict[str, Any]] | None = None,
) -> ContextReport:
    base = count_tokens(client, model, PROBE)
    system_tokens = count_tokens(client, model, PROBE, system=system) - base if system else 0
    tool_tokens = count_tokens(client, model, PROBE, tools=tools) - base if tools else 0
    total = count_tokens(client, model, messages, system=system, tools=tools)
    return ContextReport(system_tokens, tool_tokens, total - system_tokens - tool_tokens)


def ensure_room(report: ContextReport, window: int, reserve: int) -> None:
    if report.total + reserve > window:
        raise ContextFullError(
            f"Context full: {report.total} tokens + {reserve} reserved for the answer "
            f"> {window} window."
        )
