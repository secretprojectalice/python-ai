import asyncio

import httpx
import pytest

from app import key_validation
from app.key_validation import InvalidKeyError, validate_key
from app.schemas import Provider


@pytest.fixture
def seen(monkeypatch: pytest.MonkeyPatch) -> list[httpx.Request]:
    requests: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        ok = request.headers.get("authorization") == "Bearer tvly-good"
        return httpx.Response(200 if ok else 401, json={})

    monkeypatch.setattr(key_validation, "_transport", httpx.MockTransport(handler))
    return requests


def test_tavily_key_checked_with_the_usage_endpoint(seen: list[httpx.Request]) -> None:
    asyncio.run(validate_key(Provider.tavily, "tvly-good"))
    assert seen[0].method == "GET"
    assert seen[0].url == "https://api.tavily.com/usage"


def test_bad_tavily_key_rejected(seen: list[httpx.Request]) -> None:
    with pytest.raises(InvalidKeyError, match="Tavily rejected"):
        asyncio.run(validate_key(Provider.tavily, "tvly-bad"))
