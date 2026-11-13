"""A real Anthropic client whose count_tokens answers come from a simple, known rule."""

import json
from collections.abc import Callable
from typing import Any

import anthropic
import httpx2
import pytest

SYSTEM_CHARS_PER_TOKEN = 4
TOKENS_PER_TOOL = 200
TOKENS_PER_MESSAGE = 10
BASE_TOKENS = 3


def fake_count(body: dict[str, Any]) -> int:
    """The fake API's rule: 1 token per 4 characters of system prompt, 200 per tool,
    10 per message, plus 3 for every request."""
    system = body.get("system", "")
    return (
        BASE_TOKENS
        + len(system) // SYSTEM_CHARS_PER_TOKEN
        + TOKENS_PER_TOOL * len(body.get("tools", []))
        + TOKENS_PER_MESSAGE * len(body["messages"])
    )


class FakeCounter:
    def __init__(self) -> None:
        self.requests: list[dict[str, Any]] = []
        self.client = anthropic.Anthropic(
            api_key="test-key",
            max_retries=0,
            http_client=httpx2.Client(transport=httpx2.MockTransport(self._handle)),
        )

    def _handle(self, request: httpx2.Request) -> httpx2.Response:
        if not request.url.path.endswith("/count_tokens"):
            raise AssertionError("only count tokens here: use client.messages.count_tokens")
        body = json.loads(request.content)
        self.requests.append(body)
        return httpx2.Response(200, json={"input_tokens": fake_count(body)})


@pytest.fixture
def counter() -> Callable[[], FakeCounter]:
    return FakeCounter
