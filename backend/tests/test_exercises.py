import json

import pytest
from fastapi.testclient import TestClient

from app.sandbox.base import Exit, Output
from tests.conftest import FIXTURE_CONTENT
from tests.fake_sandbox import FakeSandbox

FILES = "/api/exercises/m0-hello/files"
RUNS = "/api/exercises/m0-hello/runs"

JUNIT_ONE_PASS_ONE_FAIL = """<?xml version="1.0"?>
<testsuites><testsuite>
  <testcase classname="t" name="test_ok"/>
  <testcase classname="t" name="test_bad"><failure message="assert 1 == 2"/></testcase>
</testsuite></testsuites>"""


def _events(client: TestClient, run_id: str) -> list[dict[str, object]]:
    with client.stream("GET", f"/api/runs/{run_id}/events") as response:
        assert response.headers["content-type"].startswith("text/event-stream")
        lines = [line for line in response.iter_lines() if line.startswith("data: ")]
    return [json.loads(line.removeprefix("data: ")) for line in lines]


def _start(client: TestClient, mode: str) -> str:
    response = client.post(RUNS, json={"mode": mode})
    assert response.status_code == 202
    run_id: str = response.json()["runId"]
    return run_id


# ---------- Workspace files ----------
def test_workspace_starts_from_starter(client: TestClient) -> None:
    assert client.get(FILES).json() == [{"path": "main.py", "content": 'print("hi")\n'}]


def test_save_files_persists(client: TestClient) -> None:
    files = [
        {"path": "main.py", "content": 'print("hello")\n'},
        {"path": "pkg/util.py", "content": "X = 1\n"},
    ]
    assert client.put(FILES, json=files).status_code == 204
    assert client.get(FILES).json() == files


@pytest.mark.parametrize("path", ["../escape.py", "/etc/passwd", ".hidden", "a/../../b.py"])
def test_save_files_rejects_unsafe_paths(client: TestClient, path: str) -> None:
    response = client.put(FILES, json=[{"path": path, "content": "x"}])
    assert response.status_code == 422


def test_unknown_exercise_404(client: TestClient) -> None:
    assert client.get("/api/exercises/nope/files").status_code == 404


# ---------- Runs ----------
def test_run_streams_output_and_persists(client: TestClient, sandbox: FakeSandbox) -> None:
    run_id = _start(client, "run")
    events = _events(client, run_id)
    assert events == [
        {"type": "stdout", "text": "hello\n"},
        {"type": "done", "status": "succeeded", "exitCode": 0},
    ]
    run = client.get(f"/api/runs/{run_id}").json()
    assert (run["status"], run["stdout"], run["mode"]) == ("succeeded", "hello\n", "run")

    spec = sandbox.specs[0]
    assert spec.command == ["python", "main.py"]
    assert spec.workspace_writable and spec.timeout_s == 20


def test_failed_run(client: TestClient, sandbox: FakeSandbox) -> None:
    sandbox.events = [Output("stderr", "Traceback...\n"), Exit(code=1)]
    run_id = _start(client, "run")
    assert _events(client, run_id)[-1] == {"type": "done", "status": "failed", "exitCode": 1}
    assert client.get(f"/api/runs/{run_id}").json()["stderr"] == "Traceback...\n"


def test_timed_out_run(client: TestClient, sandbox: FakeSandbox) -> None:
    sandbox.events = [Exit(code=None, timed_out=True)]
    run_id = _start(client, "run")
    assert _events(client, run_id)[-1] == {"type": "done", "status": "timed_out"}


def test_sandbox_error_is_reported(client: TestClient, sandbox: FakeSandbox) -> None:
    sandbox.error = RuntimeError("docker not running")
    run_id = _start(client, "run")
    events = _events(client, run_id)
    assert "docker not running" in str(events[0]["text"])
    assert events[-1]["status"] == "failed"


def test_check_reports_tests(client: TestClient, sandbox: FakeSandbox) -> None:
    sandbox.events = [Exit(code=1)]
    sandbox.junit = JUNIT_ONE_PASS_ONE_FAIL
    run_id = _start(client, "check")
    tests = [e["result"] for e in _events(client, run_id) if e["type"] == "test"]
    assert tests == [
        {"name": "test_ok", "passed": True},
        {"name": "test_bad", "passed": False, "message": "assert 1 == 2"},
    ]
    assert client.get(f"/api/runs/{run_id}").json()["status"] == "failed"

    spec = sandbox.specs[0]
    assert not spec.workspace_writable  # checks can't modify learner files
    assert "/check/tests" in spec.extra_dirs


def test_check_succeeds_only_when_all_tests_pass(client: TestClient, sandbox: FakeSandbox) -> None:
    sandbox.events = [Exit(code=0)]
    sandbox.junit = '<testsuite><testcase name="test_ok"/></testsuite>'
    run_id = _start(client, "check")
    assert _events(client, run_id)[-1]["status"] == "succeeded"


def test_events_replay_from_db_when_not_in_memory(client: TestClient) -> None:
    from app.runs import get_run_manager

    run_id = _start(client, "run")
    _events(client, run_id)  # wait for completion
    get_run_manager().live.clear()  # simulate a backend restart
    assert _events(client, run_id) == [
        {"type": "stdout", "text": "hello\n"},
        {"type": "done", "status": "succeeded", "exitCode": 0},
    ]


def test_unknown_run_404(client: TestClient) -> None:
    assert client.get("/api/runs/nope").status_code == 404


def test_check_without_tests_fails_fast_without_a_container(
    client: TestClient, sandbox: FakeSandbox
) -> None:
    assert client.get("/api/exercises/m1-llm-demo").json()["hasTests"] is False
    run_id = client.post("/api/exercises/m1-llm-demo/runs", json={"mode": "check"}).json()["runId"]
    events = _events(client, run_id)
    assert events == [
        {"type": "stderr", "text": "This exercise has no hidden tests to check.\n"},
        {"type": "done", "status": "failed"},
    ]
    assert sandbox.specs == []  # nothing was started


def test_failure_details_show_the_end_of_the_report() -> None:
    import xml.etree.ElementTree as ET

    from app.runs import failure_details

    report = "\n".join(f"line {i}" for i in range(100)) + "\nE   Differing items: a != b"
    element = ET.fromstring(f'<failure message="first line only">{report}</failure>')
    details = failure_details(element)
    assert details.endswith("E   Differing items: a != b")
    assert "line 0" not in details  # long reports are trimmed to their end


@pytest.mark.parametrize("mode", ["run", "check"])
def test_runs_and_checks_get_the_corpus(
    client: TestClient, sandbox: FakeSandbox, mode: str
) -> None:
    sandbox.junit = '<testsuite><testcase name="test_ok"/></testsuite>'
    _events(client, _start(client, mode))
    spec = sandbox.specs[0]
    assert spec.extra_dirs["/corpus"] == FIXTURE_CONTENT / "corpus"
    assert spec.env["CORPUS_DIR"] == "/corpus"
