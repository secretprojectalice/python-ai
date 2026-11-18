"""A real Anthropic client that answers from recorded responses and keeps the requests."""

import json
import os
from collections.abc import Callable
from pathlib import Path
from typing import Any

import anthropic
import httpx2
import pytest
from anthropic.types import Message

FIXTURES = Path(os.environ.get("FIXTURES_DIR") or Path(__file__).parent.parent / "fixtures")
ERROR_STATUS = {
    "invalid_request_error": 400,
    "rate_limit_error": 429,
    "api_error": 500,
    "overloaded_error": 529,
}


class Replay:
    def __init__(self, *names: str) -> None:
        self.responses: list[dict[str, Any]] = []
        for name in names:
            data = json.loads((FIXTURES / f"{name}.json").read_text())
            if data["type"] != "error":
                Message.model_validate(data)  # every fixture must be a valid API response
            self.responses.append(data)
        self.requests: list[dict[str, Any]] = []
        self.client = anthropic.Anthropic(
            api_key="test-key",
            max_retries=0,
            http_client=httpx2.Client(transport=httpx2.MockTransport(self._handle)),
        )

    def _handle(self, request: httpx2.Request) -> httpx2.Response:
        self.requests.append(json.loads(request.content))
        if not self.responses:
            raise AssertionError(f"unexpected model call #{len(self.requests)}")
        data = self.responses.pop(0)
        status = ERROR_STATUS[data["error"]["type"]] if data["type"] == "error" else 200
        return httpx2.Response(status, json=data)


@pytest.fixture
def replay() -> Callable[..., Replay]:
    return Replay
