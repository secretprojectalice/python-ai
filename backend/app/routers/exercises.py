from typing import Any

from fastapi import APIRouter, HTTPException, Response, status
from sqlalchemy import select

from app.content import ExerciseDef
from app.deps import CurrentUser, RunManagerDep, SandboxDep, SessionDep
from app.models import ApiKey
from app.progress import check_stats, ensure_workspace, get_progress, solution_unlocked
from app.routers.course import CourseDep
from app.schemas import (
    Exercise,
    ExerciseKind,
    ExerciseStatus,
    Hint,
    Provider,
    RunCreate,
    RunRef,
    SolutionRequest,
    WorkspaceFile,
)
from app.workspace import (
    WorkspaceError,
    delete_workspace,
    read_files,
    workspace_path,
    write_files,
)

router = APIRouter(prefix="/exercises", tags=["exercises"])
NOT_FOUND: dict[int | str, dict[str, Any]] = {404: {"description": "Exercise not found"}}


def _get_exercise(course: CourseDep, exercise_id: str) -> ExerciseDef:
    exercise = course.exercise(exercise_id)
    if exercise is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Exercise not found.")
    return exercise


@router.get("/{exercise_id}", responses=NOT_FOUND)
def get_exercise(
    exercise_id: str, course: CourseDep, user: CurrentUser, session: SessionDep
) -> Exercise:
    exercise = _get_exercise(course, exercise_id)
    stats = check_stats(session, user.id, exercise.id)
    progress = get_progress(session, user.id, exercise.id)
    session.commit()
    if stats.passed:
        state = ExerciseStatus.passed
    elif stats.attempts or workspace_path(user.id, exercise.id).exists():
        state = ExerciseStatus.in_progress
    else:
        state = ExerciseStatus.not_started
    return Exercise(
        id=exercise.id,
        lesson_id=exercise.lesson,
        title=exercise.title,
        markdown=exercise.markdown,
        kind=ExerciseKind(exercise.kind),
        entrypoint=exercise.entrypoint,
        has_tests=exercise.has_tests,
        uses_search=exercise.uses_search,
        status=state,
        attempts=stats.attempts,
        failed_checks=stats.failed,
        hints_total=len(exercise.hints),
        hints_unlocked=[
            Hint(index=i, markdown=h)
            for i, h in enumerate(exercise.hints[: progress.hints_unlocked])
        ],
        solution_unlocked=solution_unlocked(stats, progress),
        solution_revealed=progress.solution_revealed,
        gave_up=progress.gave_up,
    )


@router.post("/{exercise_id}/hints", responses={**NOT_FOUND, 409: {"description": "No more hints"}})
def unlock_hint(
    exercise_id: str, course: CourseDep, user: CurrentUser, session: SessionDep
) -> Hint:
    exercise = _get_exercise(course, exercise_id)
    progress = get_progress(session, user.id, exercise.id)
    if progress.hints_unlocked >= len(exercise.hints):
        raise HTTPException(status.HTTP_409_CONFLICT, "No more hints.")
    index = progress.hints_unlocked
    progress.hints_unlocked += 1
    session.commit()
    return Hint(index=index, markdown=exercise.hints[index])


@router.post(
    "/{exercise_id}/solution",
    responses={**NOT_FOUND, 403: {"description": "Solution still locked (pass giveUp=true)"}},
)
def reveal_solution(
    exercise_id: str,
    course: CourseDep,
    user: CurrentUser,
    session: SessionDep,
    body: SolutionRequest | None = None,
) -> list[WorkspaceFile]:
    exercise = _get_exercise(course, exercise_id)
    if not exercise.solution_dir.is_dir():
        raise HTTPException(status.HTTP_404_NOT_FOUND, "This exercise has no reference solution.")
    progress = get_progress(session, user.id, exercise.id)
    if not solution_unlocked(check_stats(session, user.id, exercise.id), progress):
        if not (body and body.give_up):
            raise HTTPException(status.HTTP_403_FORBIDDEN, "Solution is still locked.")
        progress.gave_up = True
    progress.solution_revealed = True
    session.commit()
    return [WorkspaceFile(path=p, content=c) for p, c in read_files(exercise.solution_dir).items()]


@router.post("/{exercise_id}/reset", status_code=status.HTTP_204_NO_CONTENT, responses=NOT_FOUND)
def reset_workspace(
    exercise_id: str, course: CourseDep, user: CurrentUser, session: SessionDep
) -> Response:
    """Rebuild from starter (project steps: from the previous step's result or checkpoint)."""
    exercise = _get_exercise(course, exercise_id)
    delete_workspace(workspace_path(user.id, exercise.id))
    ensure_workspace(session, user.id, exercise, course)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/{exercise_id}/files", responses=NOT_FOUND)
def get_files(
    exercise_id: str, course: CourseDep, user: CurrentUser, session: SessionDep
) -> list[WorkspaceFile]:
    root = ensure_workspace(session, user.id, _get_exercise(course, exercise_id), course)
    return [WorkspaceFile(path=p, content=c) for p, c in read_files(root).items()]


@router.put(
    "/{exercise_id}/files",
    status_code=status.HTTP_204_NO_CONTENT,
    responses={**NOT_FOUND, 422: {"description": "Invalid path or size"}},
)
def save_files(
    exercise_id: str,
    files: list[WorkspaceFile],
    course: CourseDep,
    user: CurrentUser,
    session: SessionDep,
) -> Response:
    root = ensure_workspace(session, user.id, _get_exercise(course, exercise_id), course)
    try:
        write_files(root, {f.path: f.content for f in files})
    except WorkspaceError as e:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(e)) from e
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/{exercise_id}/runs", status_code=status.HTTP_202_ACCEPTED, responses=NOT_FOUND)
async def start_run(
    exercise_id: str,
    body: RunCreate,
    course: CourseDep,
    user: CurrentUser,
    session: SessionDep,
    sandbox: SandboxDep,
    runs: RunManagerDep,
) -> RunRef:
    exercise = _get_exercise(course, exercise_id)
    workspace = ensure_workspace(session, user.id, exercise, course)
    has_tavily = session.scalar(
        select(ApiKey.id).where(ApiKey.user_id == user.id, ApiKey.provider == Provider.tavily.value)
    )
    run_id = runs.start(
        sandbox,
        user.id,
        exercise,
        body.mode,
        workspace,
        user.model,
        course.corpus_dir,
        tavily=has_tavily is not None,
    )
    return RunRef(run_id=run_id)
