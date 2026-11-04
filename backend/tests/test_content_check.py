"""Content check against real containers (skipped without Docker or the sandbox image)."""

import asyncio
import shutil
from pathlib import Path

import pytest

from app.content import load_course
from app.content_check import check_course, layers
from tests.conftest import FIXTURE_CONTENT
from tests.test_docker_sandbox import _image_available, _sandbox

docker = pytest.mark.skipif(not _image_available(), reason="Docker or sandbox image missing")


def _course_copy(tmp_path: Path) -> Path:
    target = tmp_path / "content"
    shutil.copytree(FIXTURE_CONTENT, target)
    return target


def _reports(content: Path) -> dict[str, list[str]]:
    reports = asyncio.run(check_course(load_course(content), _sandbox()))
    return {r.exercise_id: r.problems for r in reports}


def test_project_steps_are_checked_on_top_of_the_previous_solution() -> None:
    course = load_course(FIXTURE_CONTENT)
    step2 = course.exercise("m1-proj-2")
    assert step2 is not None
    step1 = course.exercise("m0-proj-1")
    assert step1 is not None
    assert layers(course, step2, with_solution=False) == [step1.solution_dir, step2.starter_dir]
    assert layers(course, step2, with_solution=True)[-1] == step2.solution_dir


@docker
def test_good_exercise_passes_and_untested_ones_are_reported(tmp_path: Path) -> None:
    problems = _reports(_course_copy(tmp_path))
    assert problems["m0-hello"] == []  # starter fails, solution passes
    assert "no tests/ folder" in problems["m1-llm-demo"][0]  # demo fixtures have no tests


@docker
def test_broken_solution_is_reported(tmp_path: Path) -> None:
    content = _course_copy(tmp_path)
    (content / "00-intro/exercises/hello/solution/main.py").write_text('print("nope")\n')
    assert "solution fails its tests (0/1" in _reports(content)["m0-hello"][0]


@docker
def test_already_solved_starter_is_reported(tmp_path: Path) -> None:
    content = _course_copy(tmp_path)
    (content / "00-intro/exercises/hello/starter/main.py").write_text('print("hello")\n')
    assert "starter already passes" in _reports(content)["m0-hello"][0]
