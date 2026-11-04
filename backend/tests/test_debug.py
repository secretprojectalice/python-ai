import pytest
from fastapi.testclient import TestClient

from app.config import get_settings
from app.sandbox.base import Exit
from tests.conftest import VALID_KEY
from tests.fake_sandbox import FakeSandbox

PASS = '<testsuite><testcase name="t"/></testsuite>'


def _make_progress(client: TestClient, sandbox: FakeSandbox) -> None:
    """Touch every kind of progress in both modules."""
    client.post("/api/lessons/m0-first/complete")
    client.post("/api/lessons/m1-loop/complete")
    client.post("/api/quizzes/m0-first/answers", json={"questionId": "q1", "selected": ["b"]})
    client.post("/api/exercises/m0-hello/hints")
    client.put("/api/exercises/m0-hello/files", json=[{"path": "main.py", "content": "mine"}])
    sandbox.events, sandbox.junit = [Exit(code=0)], PASS
    run_id = client.post("/api/exercises/m0-hello/runs", json={"mode": "check"}).json()["runId"]
    with client.stream("GET", f"/api/runs/{run_id}/events") as r:
        list(r.iter_lines())


def _statuses(client: TestClient) -> dict[str, str]:
    return {x["id"]: x["status"] for m in client.get("/api/modules").json() for x in m["lessons"]}


def test_reset_profile_restarts_onboarding_and_keeps_keys(client: TestClient) -> None:
    client.put("/api/profile/keys/anthropic", json={"key": VALID_KEY})
    client.patch("/api/profile", json={"displayName": "D", "onboardingCompleted": True})
    assert client.post("/api/debug/reset-profile", json={}).status_code == 200
    profile = client.get("/api/profile").json()
    assert (profile["displayName"], profile["onboardingCompleted"]) == ("Learner", False)
    assert profile["keys"][0]["configured"] is True


def test_reset_profile_can_remove_keys(client: TestClient) -> None:
    client.put("/api/profile/keys/anthropic", json={"key": VALID_KEY})
    client.post("/api/debug/reset-profile", json={"removeKeys": True})
    assert not any(k["configured"] for k in client.get("/api/profile").json()["keys"])


def test_reset_all_progress(client: TestClient, sandbox: FakeSandbox) -> None:
    _make_progress(client, sandbox)
    result = client.post("/api/debug/reset-progress", json={"scope": "all"}).json()
    assert result["lessons"] == 3
    assert set(_statuses(client).values()) == {"not_started"}
    exercise = client.get("/api/exercises/m0-hello").json()
    assert (exercise["status"], exercise["attempts"], exercise["hintsUnlocked"]) == (
        "not_started",
        0,
        [],
    )
    # workspace rebuilt from starter on next open
    assert client.get("/api/exercises/m0-hello/files").json()[0]["content"] == 'print("hi")\n'


def test_reset_one_module_leaves_others(client: TestClient, sandbox: FakeSandbox) -> None:
    _make_progress(client, sandbox)
    client.post("/api/debug/reset-progress", json={"scope": "module", "id": "m0"})
    statuses = _statuses(client)
    assert statuses["m0-first"] == "not_started"
    assert statuses["m1-loop"] == "completed"


def test_reset_one_lesson(client: TestClient, sandbox: FakeSandbox) -> None:
    _make_progress(client, sandbox)
    result = client.post("/api/debug/reset-progress", json={"scope": "lesson", "id": "m0-first"})
    assert result.json() == {"lessons": 1, "exercises": 1}  # m0-hello belongs to m0-first
    assert _statuses(client)["m0-first"] == "not_started"
    assert client.get("/api/exercises/m0-hello").json()["status"] == "not_started"


def test_reset_unknown_scope_id(client: TestClient) -> None:
    response = client.post("/api/debug/reset-progress", json={"scope": "module", "id": "nope"})
    assert response.status_code == 404


def test_debug_tools_can_be_disabled(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DEBUG_TOOLS", "false")
    get_settings.cache_clear()
    assert client.post("/api/debug/reset-profile", json={}).status_code == 404
