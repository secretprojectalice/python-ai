"""Exercise progress: pass status, attempts, hints, solution unlock, running-project checkpoints."""

from dataclasses import dataclass
from pathlib import Path

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.content import Course, ExerciseDef
from app.models import ExerciseProgress, Run
from app.schemas import RunMode, RunStatus
from app.workspace import create_workspace, workspace_path

SOLUTION_UNLOCK_AFTER_FAILED_CHECKS = 3


@dataclass(frozen=True)
class CheckStats:
    attempts: int
    failed: int
    passed: bool


def check_stats(session: Session, user_id: int, exercise_id: str) -> CheckStats:
    """Derived from `check` runs: the runs table is the single source of truth for passing."""
    rows = session.execute(
        select(Run.status, func.count())
        .where(
            Run.user_id == user_id,
            Run.exercise_id == exercise_id,
            Run.mode == RunMode.check.value,
            Run.status.in_(
                [RunStatus.succeeded.value, RunStatus.failed.value, RunStatus.timed_out.value]
            ),
        )
        .group_by(Run.status)
    ).all()
    counts: dict[str, int] = {status: count for status, count in rows}
    succeeded = counts.get(RunStatus.succeeded.value, 0)
    failed = sum(counts.values()) - succeeded
    return CheckStats(attempts=failed + succeeded, failed=failed, passed=succeeded > 0)


def get_progress(session: Session, user_id: int, exercise_id: str) -> ExerciseProgress:
    row = session.scalars(
        select(ExerciseProgress).where(
            ExerciseProgress.user_id == user_id, ExerciseProgress.exercise_id == exercise_id
        )
    ).first()
    if row is None:
        row = ExerciseProgress(user_id=user_id, exercise_id=exercise_id)
        session.add(row)
        session.flush()
    return row


def solution_unlocked(stats: CheckStats, progress: ExerciseProgress) -> bool:
    return (
        stats.passed
        or stats.failed >= SOLUTION_UNLOCK_AFTER_FAILED_CHECKS
        or progress.solution_revealed
    )


def _layers(session: Session, user_id: int, exercise: ExerciseDef, course: Course) -> list[Path]:
    """Directories a fresh workspace is built from, in copy order.

    Project steps start from the previous step: the learner's own files if they passed it,
    otherwise its reference solution (checkpoint). This step's starter files go on top.
    """
    if exercise.previous is None:
        return [exercise.starter_dir]
    previous = course.exercise(exercise.previous)
    assert previous is not None  # guaranteed by the content loader
    own = workspace_path(user_id, previous.id)
    if check_stats(session, user_id, previous.id).passed and own.is_dir():
        base = own
    else:
        base = previous.solution_dir
    return [base, exercise.starter_dir]


def ensure_workspace(session: Session, user_id: int, exercise: ExerciseDef, course: Course) -> Path:
    path = workspace_path(user_id, exercise.id)
    if not path.exists():
        create_workspace(path, _layers(session, user_id, exercise, course))
    return path
