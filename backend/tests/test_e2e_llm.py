"""End to end with real containers: sandbox -> gateway -> LLM proxy -> fake Anthropic API.

Needs Docker/Podman and the sandbox image (docker build -t platform-sandbox:dev sandbox-image).
Uses its own proxy port (18001) and gateway so it doesn't clash with a running dev backend.
"""

import json
import subprocess
from collections.abc import Iterator
from pathlib import Path

import httpx
import pytest
from cryptography.fernet import Fernet
from fastapi.testclient import TestClient

from app.deps import get_key_validator
from app.llm.proxy import get_upstream, proxy_app
from app.main import app
from tests.conftest import FIXTURE_CONTENT, VALID_KEY, _clear_caches, fake_validator
from tests.test_docker_sandbox import _image_available

pytestmark = pytest.mark.skipif(not _image_available(), reason="Docker or sandbox image missing")

PORT = 18001
GATEWAY = f"academy-llm-gateway-{PORT}"
EX = "/api/exercises/m1-llm-demo"
ANSWER = "An AI agent is an LLM that uses tools in a loop to reach a goal."
MESSAGE = {
    "id": "msg_e2e",
    "type": "message",
    "role": "assistant",
    "model": "claude-haiku-5-5",
    "content": [{"type": "text", "text": ANSWER}],
    "stop_reason": "end_turn",
    "stop_sequence": None,
    "usage": {"input_tokens": 21, "output_tokens": 17},
}


@pytest.fixture
def client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[TestClient]:
    for key, value in {
        "APP_SECRET_KEY": Fernet.generate_key().decode(),
        "DATABASE_URL": f"sqlite:///{tmp_path}/test.db",
        "CONTENT_DIR": str(FIXTURE_CONTENT),
        "DATA_DIR": str(tmp_path / "data"),
        "LLM_PROXY_ENABLED": "true",
        "LLM_PROXY_PORT": str(PORT),
    }.items():
        monkeypatch.setenv(key, value)
    _clear_caches()
    from app.deps import get_sandbox

    get_sandbox.cache_clear()  # real DockerSandbox built from the settings above
    app.dependency_overrides[get_key_validator] = lambda: fake_validator
    proxy_app.dependency_overrides[get_upstream] = lambda: httpx.AsyncClient(
        transport=httpx.MockTransport(lambda _: httpx.Response(200, json=MESSAGE))
    )
    with TestClient(app) as c:  # lifespan: creates network + gateway, starts proxy on :18001
        c.put("/api/profile/keys/anthropic", json={"key": VALID_KEY})
        yield c
    app.dependency_overrides.clear()
    proxy_app.dependency_overrides.clear()
    _clear_caches()
    get_sandbox.cache_clear()
    subprocess.run(["docker", "rm", "-f", GATEWAY], capture_output=True)


def _run(client: TestClient) -> tuple[str, list[dict[str, object]]]:
    run_id: str = client.post(f"{EX}/runs", json={"mode": "run"}).json()["runId"]
    with client.stream("GET", f"/api/runs/{run_id}/events") as response:
        events = [json.loads(x[6:]) for x in response.iter_lines() if x.startswith("data: ")]
    return run_id, events


def _stdout(events: list[dict[str, object]]) -> str:
    return "".join(str(e["text"]) for e in events if e["type"] == "stdout")


def test_real_sdk_call_goes_through_gateway_and_proxy(client: TestClient) -> None:
    run_id, events = _run(client)
    stderr = "".join(str(e["text"]) for e in events if e["type"] == "stderr")
    assert events[-1]["status"] == "succeeded", stderr
    assert _stdout(events) == f"{ANSWER}\ntokens: 21 in / 17 out\n"

    span = client.get(f"/api/runs/{run_id}").json()["trace"][0]
    assert (span["model"], span["inputTokens"], span["outputTokens"]) == (
        "claude-haiku-5-5",
        21,
        17,
    )


def test_llm_network_reaches_only_the_gateway(client: TestClient) -> None:
    probe = f"""
import socket
def probe(host, port):
    try:
        socket.create_connection((host, port), timeout=3).close()
        return "open"
    except OSError:
        return "blocked"
print("internet", probe("1.1.1.1", 80))
print("platform-api", probe("host.containers.internal", 8000))
print("proxy-direct", probe("host.containers.internal", {PORT}))
print("gateway", probe("{GATEWAY}", 8080))
"""
    client.put(f"{EX}/files", json=[{"path": "main.py", "content": probe}])
    _, events = _run(client)
    assert _stdout(events).split("\n")[:4] == [
        "internet blocked",
        "platform-api blocked",
        "proxy-direct blocked",
        "gateway open",
    ]
