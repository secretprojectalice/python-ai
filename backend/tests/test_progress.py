import json

from fastapi.testclient import TestClient

from app.sandbox.base import Exit
from tests.fake_sandbox import FakeSandbox

EX = "/api/exercises/m0-hello"
PASS_JUNIT = '<testsuite><testcase name="test_ok"/></testsuite>'
FAIL_JUNIT = '<testsuite><testcase name="t"><failure message="no"/></testcase></testsuite>'


def _check(client: TestClient, sandbox: FakeSandbox, exercise: str, passed: bool) -> None:
    sandbox.events = [Exit(code=0 if passed else 1)]
    sandbox.junit = PASS_JUNIT if passed else FAIL_JUNIT
    run_id = client.post(f"/api/exercises/{exercise}/runs", json={"mode": "check"}).json()["runId"]
    with client.stream("GET", f"/api/runs/{run_id}/events") as response:
        last = [line for line in response.iter_lines() if line.startswith("data: ")][-1]
    assert json.loads(last.removeprefix("data: "))["type"] == "done"


def test_fresh_exercise(client: TestClient) -> None:
    body = client.get(EX).json()
    assert body["status"] == "not_started"
    assert (body["attempts"], body["hintsTotal"], body["hintsUnlocked"]) == (0, 2, [])
    assert body["solutionUnlocked"] is False
    assert body["entrypoint"] == "main.py"


def test_opening_files_marks_in_progress(client: TestClient) -> None:
    client.get(f"{EX}/files")
    assert client.get(EX).json()["status"] == "in_progress"


def test_hints_unlock_one_by_one(client: TestClient) -> None:
    assert client.post(f"{EX}/hints").json() == {"index": 0, "markdown": "Use `print`."}
    assert client.post(f"{EX}/hints").json()["index"] == 1
    assert client.post(f"{EX}/hints").status_code == 409
    assert len(client.get(EX).json()["hintsUnlocked"]) == 2


def test_solution_locked_until_give_up(client: TestClient) -> None:
    assert client.post(f"{EX}/solution").status_code == 403
    files = client.post(f"{EX}/solution", json={"giveUp": True}).json()
    assert files == [{"path": "main.py", "content": 'print("hello")\n'}]
    body = client.get(EX).json()
    assert (body["solutionRevealed"], body["gaveUp"], body["solutionUnlocked"]) == (
        True,
        True,
        True,
    )


def test_solution_unlocks_after_three_failed_checks(
    client: TestClient, sandbox: FakeSandbox
) -> None:
    for _ in range(3):
        _check(client, sandbox, "m0-hello", passed=False)
    body = client.get(EX).json()
    assert (body["attempts"], body["failedChecks"], body["solutionUnlocked"]) == (3, 3, True)
    assert client.post(f"{EX}/solution").status_code == 200
    assert client.get(EX).json()["gaveUp"] is False


def test_pass_unlocks_solution_and_marks_lesson(client: TestClient, sandbox: FakeSandbox) -> None:
    _check(client, sandbox, "m0-hello", passed=True)
    body = client.get(EX).json()
    assert (body["status"], body["solutionUnlocked"]) == ("passed", True)
    assert client.get("/api/lessons/m0-first").json()["status"] == "in_progress"


def test_reset_restores_starter(client: TestClient) -> None:
    client.put(
        f"{EX}/files",
        json=[{"path": "main.py", "content": "broken"}, {"path": "x.py", "content": ""}],
    )
    assert client.post(f"{EX}/reset").status_code == 204
    assert client.get(f"{EX}/files").json() == [{"path": "main.py", "content": 'print("hi")\n'}]


def _files(client: TestClient, exercise: str) -> dict[str, str]:
    return {f["path"]: f["content"] for f in client.get(f"/api/exercises/{exercise}/files").json()}


def test_project_step_starts_from_checkpoint_when_previous_not_passed(client: TestClient) -> None:
    assert _files(client, "m1-proj-2") == {
        "agent.py": "STEP = 1  # reference\n",  # previous step's reference solution
        "tools.py": "TOOLS = []\n",  # this step's starter on top
    }


def test_project_step_starts_from_own_work_when_previous_passed(
    client: TestClient, sandbox: FakeSandbox
) -> None:
    client.put(
        "/api/exercises/m0-proj-1/files", json=[{"path": "agent.py", "content": "STEP = 'mine'\n"}]
    )
    _check(client, sandbox, "m0-proj-1", passed=True)
    assert _files(client, "m1-proj-2")["agent.py"] == "STEP = 'mine'\n"
