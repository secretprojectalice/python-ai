"""LLM proxy: learner code (fake sandbox) -> proxy -> fake Anthropic API."""

import json
from collections.abc import AsyncIterator, Iterator
from dataclasses import dataclass, field

import httpx
import pytest
from fastapi.testclient import TestClient

from app.llm.pricing import Usage, cost_usd
from app.llm.proxy import get_upstream, proxy_app
from app.runs import NO_TAVILY_NOTICE
from app.sandbox.base import RunSpec
from tests.conftest import VALID_KEY
from tests.fake_sandbox import FakeSandbox

RUNS = "/api/exercises/m0-hello/runs"
BODY = {
    "model": "claude-haiku-5-5",
    "max_tokens": 100,
    "messages": [{"role": "user", "content": "hi"}],
}
JSON_RESPONSE = {
    "id": "msg_1",
    "type": "message",
    "model": "claude-haiku-5-5",
    "content": [{"type": "text", "text": "Hello!"}],
    "stop_reason": "end_turn",
    "usage": {"input_tokens": 100, "output_tokens": 20},
}


TAVILY_BODY = {"query": "agent memory", "max_results": 2}
TAVILY_RESPONSE = {
    "query": "agent memory",
    "results": [
        {"title": "Memory", "url": "https://example.com/m", "content": "...", "score": 0.9}
    ],
    "response_time": 0.5,
}


def _sse(*events: dict[str, object]) -> bytes:
    return b"".join(f"event: {e['type']}\ndata: {json.dumps(e)}\n\n".encode() for e in events)


STREAM = _sse(
    {
        "type": "message_start",
        "message": {"id": "msg_2", "model": "claude-haiku-5-5", "role": "assistant",
                    "usage": {"input_tokens": 100, "output_tokens": 1}},
    },
    {"type": "content_block_start", "index": 0, "content_block": {"type": "text", "text": ""}},
    {"type": "content_block_delta", "index": 0, "delta": {"type": "text_delta", "text": "Hel"}},
    {"type": "content_block_delta", "index": 0, "delta": {"type": "text_delta", "text": "lo"}},
    {"type": "content_block_stop", "index": 0},
    {"type": "content_block_start", "index": 1,
     "content_block": {"type": "tool_use", "id": "t1", "name": "search", "input": {}}},
    {"type": "content_block_delta", "index": 1,
     "delta": {"type": "input_json_delta", "partial_json": '{"q": '}},
    {"type": "content_block_delta", "index": 1,
     "delta": {"type": "input_json_delta", "partial_json": '"agents"}'}},
    {"type": "content_block_stop", "index": 1},
    {"type": "message_delta", "delta": {"stop_reason": "tool_use"}, "usage": {"output_tokens": 20}},
    {"type": "message_stop"},
)  # fmt: skip


async def _chunks(data: bytes, size: int = 50) -> AsyncIterator[bytes]:
    for i in range(0, len(data), size):  # small chunks: SSE events split across reads
        yield data[i : i + size]


@dataclass
class Upstream:
    """Fake Anthropic API that records what the proxy sent."""

    requests: list[httpx.Request] = field(default_factory=list)

    def handler(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        if request.url.host == "api.tavily.com":
            return httpx.Response(200, json=TAVILY_RESPONSE)
        if json.loads(request.content).get("stream"):
            # A real network stream: bytes content would be pre-read by httpx.
            return httpx.Response(
                200, content=_chunks(STREAM), headers={"content-type": "text/event-stream"}
            )
        return httpx.Response(200, json=JSON_RESPONSE, headers={"request-id": "req_1"})


@pytest.fixture
def upstream() -> Iterator[Upstream]:
    fake = Upstream()
    proxy_app.dependency_overrides[get_upstream] = lambda: httpx.AsyncClient(
        transport=httpx.MockTransport(fake.handler)
    )
    yield fake
    proxy_app.dependency_overrides.clear()


@dataclass
class Learner:
    """Plays the learner's code: calls the proxy with whatever token the sandbox received."""

    body: dict[str, object] = field(default_factory=lambda: dict(BODY))
    token: str | None = None  # override to test bad tokens
    path: str = "/v1/messages"
    responses: list[httpx.Response] = field(default_factory=list)

    async def __call__(self, spec: RunSpec) -> None:
        token = self.token or spec.env["ANTHROPIC_API_KEY"]
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=proxy_app), base_url="http://proxy"
        ) as proxy:
            response = await proxy.post(
                self.path,
                json=self.body,
                headers={"authorization": f"Bearer {token}", "anthropic-version": "2026-10-21"},
            )
            self.responses.append(response)  # post() has already read the body


def _run(client: TestClient, sandbox: FakeSandbox, learner: Learner) -> tuple[str, list[dict]]:  # type: ignore[type-arg]
    sandbox.during = learner
    run_id: str = client.post(RUNS, json={"mode": "run"}).json()["runId"]
    with client.stream("GET", f"/api/runs/{run_id}/events") as response:
        events = [json.loads(x[6:]) for x in response.iter_lines() if x.startswith("data: ")]
    return run_id, events


@pytest.fixture
def with_key(client: TestClient) -> None:
    client.put("/api/profile/keys/anthropic", json={"key": VALID_KEY})


def test_run_gets_token_and_proxy_url_not_real_key(
    client: TestClient, sandbox: FakeSandbox, with_key: None
) -> None:
    client.post(RUNS, json={"mode": "run"})
    env = sandbox.specs[0].env
    assert env["ANTHROPIC_BASE_URL"] == "http://academy-llm-gateway-8001:8080"
    assert env["ANTHROPIC_API_KEY"] != VALID_KEY and len(env["ANTHROPIC_API_KEY"]) > 30


def test_run_gets_the_profile_model(client: TestClient, sandbox: FakeSandbox) -> None:
    client.patch("/api/profile", json={"model": "claude-sonnet-5-5"})
    client.post(RUNS, json={"mode": "run"})
    assert sandbox.specs[0].env["AGENT_MODEL"] == "claude-sonnet-5-5"


def test_check_runs_get_no_llm_access(client: TestClient, sandbox: FakeSandbox) -> None:
    client.post(RUNS, json={"mode": "check"})
    assert "ANTHROPIC_API_KEY" not in sandbox.specs[0].env
    assert "AGENT_MODEL" not in sandbox.specs[0].env


def test_proxy_swaps_token_for_real_key_and_records_trace(
    client: TestClient, sandbox: FakeSandbox, upstream: Upstream, with_key: None
) -> None:
    learner = Learner()
    run_id, events = _run(client, sandbox, learner)

    assert learner.responses[0].status_code == 200
    assert learner.responses[0].json() == JSON_RESPONSE
    sent = upstream.requests[0]
    assert sent.url == "https://api.anthropic.com/v1/messages"
    assert sent.headers["x-api-key"] == VALID_KEY
    assert "authorization" not in sent.headers  # the run token never leaves the platform
    assert sent.headers["anthropic-version"] == "2026-10-21"

    span = next(e["span"] for e in events if e["type"] == "trace")
    assert (span["model"], span["inputTokens"], span["outputTokens"]) == (
        "claude-haiku-5-5",
        100,
        20,
    )
    assert span["costUsd"] == pytest.approx(0.00002)
    assert span["request"]["messages"][0]["content"] == "hi"

    run = client.get(f"/api/runs/{run_id}").json()
    assert run["totals"] == {
        "llmCalls": 1,
        "inputTokens": 100,
        "outputTokens": 20,
        "costUsd": 0.00002,
    }
    assert client.get("/api/profile").json()["monthSpendUsd"] == pytest.approx(0.00002)


def test_streaming_passes_through_and_is_rebuilt(
    client: TestClient, sandbox: FakeSandbox, upstream: Upstream, with_key: None
) -> None:
    learner = Learner(body={**BODY, "stream": True})
    run_id, events = _run(client, sandbox, learner)
    assert learner.responses, [e.get("text") for e in events]  # on failure, show run errors

    assert learner.responses[0].content == STREAM  # byte-for-byte relay
    span = client.get(f"/api/runs/{run_id}").json()["trace"][0]
    assert (span["outputTokens"], span["stopReason"], span["toolUses"]) == (
        20,
        "tool_use",
        ["search"],
    )
    content = span["response"]["content"]
    assert content[0]["text"] == "Hello"
    assert content[1]["input"] == {"q": "agents"}


def test_invalid_token_rejected(
    client: TestClient, sandbox: FakeSandbox, upstream: Upstream, with_key: None
) -> None:
    learner = Learner(token="not-a-run-token")
    _run(client, sandbox, learner)
    assert learner.responses[0].status_code == 401
    assert learner.responses[0].json()["error"]["type"] == "authentication_error"
    assert upstream.requests == []


def test_token_expires_with_the_run(
    client: TestClient, sandbox: FakeSandbox, upstream: Upstream, with_key: None
) -> None:
    _, _ = _run(client, sandbox, Learner())
    stale = Learner(token=sandbox.specs[0].env["ANTHROPIC_API_KEY"])
    _run(client, sandbox, stale)  # second run reuses the first run's token
    assert stale.responses[0].status_code == 401


def test_missing_profile_key(client: TestClient, sandbox: FakeSandbox, upstream: Upstream) -> None:
    learner = Learner()
    _run(client, sandbox, learner)
    assert learner.responses[0].status_code == 401
    assert "No Anthropic API key" in learner.responses[0].json()["error"]["message"]


def test_budget_warning_once_crossed(
    client: TestClient, sandbox: FakeSandbox, upstream: Upstream, with_key: None
) -> None:
    client.patch("/api/profile", json={"monthlyBudgetUsd": 0.00001})
    _, events = _run(client, sandbox, Learner())
    warnings = [e for e in events if e["type"] == "warning"]
    assert len(warnings) == 1 and "budget" in warnings[0]["text"]
    _, events = _run(client, sandbox, Learner())  # already over: no repeat warning
    assert not [e for e in events if e["type"] == "warning"]


def test_cost_rules() -> None:
    assert cost_usd("claude-sonnet-5-5", Usage(1_000_000, 1_000_000)) == pytest.approx(12.0)
    assert cost_usd("claude-opus-5-5", Usage(cache_read_tokens=1_000_000)) == pytest.approx(0.20)
    # cache writes cost 1.25x input
    assert cost_usd("claude-opus-5-5", Usage(cache_write_tokens=1_000_000)) == pytest.approx(5.0)
    # Haiku long-prompt pricing above 100K prompt tokens
    assert cost_usd("claude-haiku-5-5", Usage(200_000, 0)) == pytest.approx(0.10)
    assert cost_usd("unknown-model", Usage(1, 1)) is None


@pytest.fixture
def with_tavily_key(client: TestClient) -> None:
    client.put("/api/profile/keys/tavily", json={"key": "tvly-real-key"})


def test_run_gets_tavily_settings_only_with_a_key(
    client: TestClient, sandbox: FakeSandbox, with_key: None
) -> None:
    client.post(RUNS, json={"mode": "run"})
    assert "TAVILY_API_KEY" not in sandbox.specs[0].env
    client.put("/api/profile/keys/tavily", json={"key": "tvly-real-key"})
    client.post(RUNS, json={"mode": "run"})
    env = sandbox.specs[1].env
    assert env["TAVILY_BASE_URL"] == "http://academy-llm-gateway-8001:8080/tavily"
    assert env["TAVILY_API_KEY"] == env["ANTHROPIC_API_KEY"]  # the run token, not the real key
    client.post(RUNS, json={"mode": "check"})
    assert "TAVILY_API_KEY" not in sandbox.specs[2].env


def test_tavily_search_swaps_token_and_records_trace(
    client: TestClient,
    sandbox: FakeSandbox,
    upstream: Upstream,
    with_key: None,
    with_tavily_key: None,
) -> None:
    learner = Learner(body=TAVILY_BODY, path="/tavily/search")
    run_id, events = _run(client, sandbox, learner)

    assert learner.responses[0].status_code == 200
    assert learner.responses[0].json() == TAVILY_RESPONSE
    sent = upstream.requests[0]
    assert sent.url == "https://api.tavily.com/search"
    assert sent.headers["authorization"] == "Bearer tvly-real-key"
    assert json.loads(sent.content) == TAVILY_BODY

    span = next(e["span"] for e in events if e["type"] == "trace")
    assert (span["endpoint"], span.get("model"), span["costUsd"]) == ("tavily_search", None, 0.0)
    assert span["response"]["results"][0]["title"] == "Memory"
    assert client.get("/api/profile").json()["monthSpendUsd"] == 0  # Tavily bills separately
    assert client.get(f"/api/runs/{run_id}").json()["totals"]["llmCalls"] == 1


def test_tavily_without_a_key(
    client: TestClient, sandbox: FakeSandbox, upstream: Upstream, with_key: None
) -> None:
    learner = Learner(body=TAVILY_BODY, path="/tavily/extract")
    _run(client, sandbox, learner)
    assert learner.responses[0].status_code == 401
    assert "No Tavily API key" in learner.responses[0].json()["detail"]["error"]
    assert upstream.requests == []


def test_search_exercise_warns_without_a_tavily_key(
    client: TestClient, sandbox: FakeSandbox, with_key: None
) -> None:
    from app.content import get_course

    exercise = get_course().exercise("m0-hello")
    assert exercise is not None
    exercise.uses_search = True
    _, events = _run(client, sandbox, Learner())
    assert events[0] == {"type": "warning", "text": NO_TAVILY_NOTICE}

    client.put("/api/profile/keys/tavily", json={"key": "tvly-real-key"})
    _, events = _run(client, sandbox, Learner())
    assert not [e for e in events if e["type"] == "warning"]
