"""Executes runs in the background, fans out live events, persists results."""

import asyncio
import hashlib
import secrets
import shutil
import uuid
import xml.etree.ElementTree as ET
from collections.abc import AsyncIterator
from datetime import UTC, datetime
from functools import lru_cache, partial
from pathlib import Path

from sqlalchemy.orm import Session

from app.config import get_settings
from app.content import ExerciseDef
from app.db import get_engine
from app.models import Run
from app.sandbox.base import Exit, Output, RunSpec, Sandbox
from app.schemas import RunEvent, RunMode, RunStatus, TestResult

MAX_STORED_OUTPUT = 1_000_000  # chars per stream
KEEP_FINISHED_IN_MEMORY = 100


class LiveRun:
    """In-memory event log of one run; any number of followers can replay and tail it."""

    def __init__(self) -> None:
        self.events: list[RunEvent] = []
        self.done = False
        self._changed = asyncio.Condition()

    async def publish(self, event: RunEvent, *, final: bool = False) -> None:
        async with self._changed:
            self.events.append(event)
            self.done = self.done or final
            self._changed.notify_all()

    def _has_news(self, sent: int) -> bool:
        return sent < len(self.events) or self.done

    async def follow(self) -> AsyncIterator[RunEvent]:
        sent = 0
        while True:
            async with self._changed:
                await self._changed.wait_for(partial(self._has_news, sent))
                batch, finished = self.events[sent:], self.done
            sent += len(batch)
            for event in batch:
                yield event
            if finished and sent == len(self.events):
                return


def build_spec(
    mode: RunMode,
    exercise: ExerciseDef,
    workspace: Path,
    out_dir: Path,
    llm_token: str | None = None,
    model: str | None = None,
    corpus_dir: Path | None = None,
    tavily: bool = False,
) -> RunSpec:
    # The shared article corpus, read-only, for search and retrieval exercises.
    corpus: dict[str, Path] = {"/corpus": corpus_dir} if corpus_dir else {}
    corpus_env = {"CORPUS_DIR": "/corpus"} if corpus_dir else {}
    if mode is RunMode.run:
        # The learner's model preference, read by exercise code like any other setting.
        env = corpus_env | ({"AGENT_MODEL": model} if model else {})
        if llm_token:
            # The SDK in the sandbox talks to our proxy with a run token, never the real key.
            env |= {
                "ANTHROPIC_BASE_URL": get_settings().sandbox_llm_base_url,
                "ANTHROPIC_API_KEY": llm_token,
            }
            if tavily:
                # Same token: the proxy swaps it for the learner's Tavily key.
                env |= {
                    "TAVILY_BASE_URL": f"{get_settings().sandbox_llm_base_url}/tavily",
                    "TAVILY_API_KEY": llm_token,
                }
        return RunSpec(
            command=["python", exercise.entrypoint],
            workspace=workspace,
            extra_dirs=corpus,
            env=env,
            timeout_s=exercise.timeout_s,
            network="llm" if llm_token else "none",
        )
    extra = {"/check/tests": exercise.tests_dir, **corpus}
    if exercise.fixtures_dir.is_dir():
        extra["/check/fixtures"] = exercise.fixtures_dir
    return RunSpec(
        command=[
            "python",
            "-m",
            "pytest",
            "/check/tests",
            "-vv",  # full assertion diffs in the report (pytest truncates them otherwise)
            "--tb=short",
            "-p",
            "no:cacheprovider",
            "--rootdir=/check",
            "--junitxml=/out/junit.xml",
        ],  # fmt: skip
        workspace=workspace,
        workspace_writable=False,  # checks must not alter the learner's files
        extra_dirs=extra,
        output_dir=out_dir,
        env={"PYTHONPATH": "/workspace", "FIXTURES_DIR": "/check/fixtures", **corpus_env},
        timeout_s=exercise.timeout_s,
    )


NO_TAVILY_NOTICE = (
    "No Tavily key on your profile: searching the bundled corpus. Add one on the Profile page."
)


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def parse_junit(path: Path) -> list[TestResult]:
    if not path.exists():
        return []
    results = []
    for case in ET.parse(path).getroot().iter("testcase"):
        problem = next((c for c in case if c.tag in ("failure", "error")), None)
        results.append(
            TestResult(
                name=case.get("name", "?"),
                passed=problem is None and case.find("skipped") is None,
                message=None if problem is None else failure_details(problem),
            )
        )
    return results


def failure_details(element: ET.Element, max_lines: int = 40, max_chars: int = 4000) -> str:
    """The useful part of a failure: the end of pytest's report (the assertion and its diff).

    The `message` attribute is only the first line, which cuts off right before the diff.
    """
    text = (element.text or "").strip()
    if not text:
        return element.get("message") or "Test failed"
    tail = "\n".join(text.splitlines()[-max_lines:])
    return tail[-max_chars:]


class RunManager:
    def __init__(self) -> None:
        self.live: dict[str, LiveRun] = {}
        self._tasks: set[asyncio.Task[None]] = set()

    def start(
        self,
        sandbox: Sandbox,
        user_id: int,
        exercise: ExerciseDef,
        mode: RunMode,
        workspace: Path,
        model: str | None = None,
        corpus_dir: Path | None = None,
        tavily: bool = False,
    ) -> str:
        run_id = uuid.uuid4().hex
        # Checks are deterministic (recorded fixtures), so only live runs get LLM access.
        llm_token = secrets.token_urlsafe(32) if mode is RunMode.run else None
        with Session(get_engine()) as session:
            session.add(
                Run(
                    id=run_id,
                    user_id=user_id,
                    exercise_id=exercise.id,
                    mode=mode.value,
                    status=RunStatus.queued.value,
                    llm_token_hash=hash_token(llm_token) if llm_token else None,
                )
            )
            session.commit()
        self.live[run_id] = LiveRun()
        if mode is RunMode.check and not exercise.has_tests:
            task = asyncio.create_task(
                self._fail(run_id, "This exercise has no hidden tests to check.\n")
            )
            self._tasks.add(task)
            task.add_done_callback(self._tasks.discard)
            return run_id
        out_dir = get_settings().data_dir / "runs" / run_id
        spec = build_spec(mode, exercise, workspace, out_dir, llm_token, model, corpus_dir, tavily)
        notice = (
            NO_TAVILY_NOTICE
            if mode is RunMode.run and exercise.uses_search and not tavily
            else None
        )
        task = asyncio.create_task(self._execute(sandbox, run_id, mode, spec, notice))
        self._tasks.add(task)
        task.add_done_callback(self._tasks.discard)
        return run_id

    async def _execute(
        self, sandbox: Sandbox, run_id: str, mode: RunMode, spec: RunSpec, notice: str | None = None
    ) -> None:
        live = self.live[run_id]
        if notice:
            await live.publish(RunEvent(type="warning", text=notice))
        out_dir = get_settings().data_dir / "runs" / run_id
        out_dir.mkdir(parents=True, exist_ok=True)
        stdout: list[str] = []
        stderr: list[str] = []
        exit_event = Exit(code=None)
        _update(run_id, status=RunStatus.running.value)
        try:
            async for event in sandbox.run(spec):
                if isinstance(event, Output):
                    (stdout if event.stream == "stdout" else stderr).append(event.text)
                    await live.publish(RunEvent(type=event.stream, text=event.text))
                else:
                    exit_event = event
        except Exception as e:  # sandbox failure, e.g. Docker not running
            msg = f"Sandbox error: {e}\n"
            stderr.append(msg)
            await live.publish(RunEvent(type="stderr", text=msg))

        tests = parse_junit(out_dir / "junit.xml") if mode is RunMode.check else []
        shutil.rmtree(out_dir, ignore_errors=True)
        for result in tests:
            await live.publish(RunEvent(type="test", result=result))

        if exit_event.timed_out:
            status = RunStatus.timed_out
        elif exit_event.code == 0 and (
            mode is RunMode.run or (tests and all(t.passed for t in tests))
        ):
            status = RunStatus.succeeded
        else:
            status = RunStatus.failed
        _update(
            run_id,
            status=status.value,
            exit_code=exit_event.code,
            stdout="".join(stdout)[:MAX_STORED_OUTPUT],
            stderr="".join(stderr)[:MAX_STORED_OUTPUT],
            tests=[t.model_dump() for t in tests],
            finished_at=datetime.now(UTC),
        )
        await live.publish(
            RunEvent(type="done", status=status, exit_code=exit_event.code), final=True
        )
        self._prune()

    async def _fail(self, run_id: str, message: str) -> None:
        live = self.live[run_id]
        _update(
            run_id, status=RunStatus.failed.value, stderr=message, finished_at=datetime.now(UTC)
        )
        await live.publish(RunEvent(type="stderr", text=message))
        await live.publish(RunEvent(type="done", status=RunStatus.failed), final=True)

    def _prune(self) -> None:
        finished = [rid for rid, live in self.live.items() if live.done]
        for rid in finished[:-KEEP_FINISHED_IN_MEMORY]:
            del self.live[rid]


def _update(run_id: str, **fields: object) -> None:
    with Session(get_engine()) as session:
        run = session.get(Run, run_id)
        assert run is not None
        for key, value in fields.items():
            setattr(run, key, value)
        session.commit()


@lru_cache
def get_run_manager() -> RunManager:
    return RunManager()
