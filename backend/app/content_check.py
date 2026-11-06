"""Content check: every exercise's hidden tests must fail on starter/ and pass on solution/.

    uv run python -m app.content_check                    # checks ../content
    uv run python -m app.content_check --content-dir DIR

Runs the real sandbox (Docker/Podman + platform-sandbox image), exactly like a learner's Check.
Exit code 1 when any exercise has a problem.
"""

import argparse
import asyncio
import sys
import tempfile
from dataclasses import dataclass, field
from pathlib import Path

from app.config import get_settings
from app.content import Course, ExerciseDef, load_course
from app.runs import build_spec, parse_junit
from app.sandbox.base import Exit, Output, Sandbox
from app.sandbox.docker import DockerSandbox
from app.schemas import RunMode
from app.workspace import create_workspace

PARALLEL = 4


@dataclass
class Report:
    exercise_id: str
    problems: list[str] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return not self.problems


def layers(course: Course, exercise: ExerciseDef, *, with_solution: bool) -> list[Path]:
    """What a learner starts from (+ this step's solution for the solution check)."""
    base: list[Path] = []
    if exercise.previous:
        previous = course.exercise(exercise.previous)
        assert previous is not None  # validated by the loader
        base.append(previous.solution_dir)
    base.append(exercise.starter_dir)
    if with_solution:
        base.append(exercise.solution_dir)
    return base


async def _run_check(
    sandbox: Sandbox, course: Course, exercise: ExerciseDef, workspace_layers: list[Path]
) -> tuple[bool, str]:
    """Run the hidden tests on a fresh workspace. Returns (all passed, short summary)."""
    with tempfile.TemporaryDirectory(prefix="content-check-") as tmp:
        workspace, out = Path(tmp) / "workspace", Path(tmp) / "out"
        create_workspace(workspace, workspace_layers)
        out.mkdir()
        stderr: list[str] = []
        exit_event = Exit(code=None)
        async for event in sandbox.run(
            build_spec(RunMode.check, exercise, workspace, out, corpus_dir=course.corpus_dir)
        ):
            if isinstance(event, Output) and event.stream == "stderr":
                stderr.append(event.text)
            elif isinstance(event, Exit):
                exit_event = event
        tests = parse_junit(out / "junit.xml")
    if exit_event.timed_out:
        return False, "timed out"
    if not tests:
        tail = "".join(stderr).strip().splitlines()[-1:] or ["no test results"]
        return False, f"no test results ({tail[0][:120]})"
    passed = sum(t.passed for t in tests)
    return passed == len(tests) and exit_event.code == 0, f"{passed}/{len(tests)} tests passed"


async def check_exercise(sandbox: Sandbox, course: Course, exercise: ExerciseDef) -> Report:
    report = Report(exercise.id)
    if not exercise.tests_dir.is_dir():
        report.problems.append("no tests/ folder: Check can't grade this exercise")
    if not exercise.solution_dir.is_dir():
        report.problems.append("no solution/ folder: nothing to reveal or check against")
    if not report.ok:
        return report

    starter_ok, starter_summary = await _run_check(
        sandbox, course, exercise, layers(course, exercise, with_solution=False)
    )
    solution_ok, solution_summary = await _run_check(
        sandbox, course, exercise, layers(course, exercise, with_solution=True)
    )
    if starter_ok:
        report.problems.append(f"starter already passes the tests ({starter_summary})")
    else:
        report.notes.append(f"starter fails as expected ({starter_summary})")
    if solution_ok:
        report.notes.append(f"solution passes ({solution_summary})")
    else:
        report.problems.append(f"solution fails its tests ({solution_summary})")
    return report


async def check_course(course: Course, sandbox: Sandbox) -> list[Report]:
    limit = asyncio.Semaphore(PARALLEL)

    async def one(exercise: ExerciseDef) -> Report:
        async with limit:
            return await check_exercise(sandbox, course, exercise)

    exercises = [e for m in course.modules for e in m.exercises]
    return list(await asyncio.gather(*(one(e) for e in exercises)))


def main() -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawTextHelpFormatter
    )
    parser.add_argument("--content-dir", type=Path, default=None)
    args = parser.parse_args()

    settings = get_settings()
    content_dir = args.content_dir or settings.content_dir
    course = load_course(content_dir)  # raises ContentError on structural problems
    sandbox = DockerSandbox(
        settings.sandbox_image,
        network=settings.sandbox_network,
        gateway_name=settings.gateway_name,
        gateway_target=f"{settings.sandbox_host_alias}:{settings.llm_proxy_port}",
    )
    reports = asyncio.run(check_course(course, sandbox))

    print(f"Content check: {content_dir}\n")
    corpus_ok = bool(course.corpus)
    if corpus_ok:
        print(f"✓ corpus: {len(course.corpus)} articles\n")
    else:
        print("✗ corpus\n    problem: no corpus/ folder (search exercises need it)\n")
    for r in reports:
        print(f"{'✓' if r.ok else '✗'} {r.exercise_id}")
        for line in r.problems:
            print(f"    problem: {line}")
        for line in r.notes:
            print(f"    {line}")
    failed = [r for r in reports if not r.ok]
    print(f"\n{len(reports) - len(failed)}/{len(reports)} exercises OK")
    return 1 if failed or not corpus_ok else 0


if __name__ == "__main__":
    sys.exit(main())
