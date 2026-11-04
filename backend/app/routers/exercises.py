from typing import Any

from fastapi import APIRouter, HTTPException, Response, status

from app.content import ExerciseDef
from app.deps import CurrentUser, RunManagerDep, SandboxDep
from app.routers.course import CourseDep
from app.schemas import RunCreate, RunRef, WorkspaceFile
from app.workspace import WorkspaceError, read_files, workspace_dir, write_files

router = APIRouter(prefix="/exercises", tags=["exercises"])
NOT_FOUND: dict[int | str, dict[str, Any]] = {404: {"description": "Exercise not found"}}


def _get_exercise(course: CourseDep, exercise_id: str) -> ExerciseDef:
    exercise = course.exercise(exercise_id)
    if exercise is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Exercise not found.")
    return exercise


@router.get("/{exercise_id}/files", responses=NOT_FOUND)
def get_files(exercise_id: str, course: CourseDep, user: CurrentUser) -> list[WorkspaceFile]:
    root = workspace_dir(user.id, _get_exercise(course, exercise_id))
    return [WorkspaceFile(path=p, content=c) for p, c in read_files(root).items()]


@router.put(
    "/{exercise_id}/files",
    status_code=status.HTTP_204_NO_CONTENT,
    responses={**NOT_FOUND, 422: {"description": "Invalid path or size"}},
)
def save_files(
    exercise_id: str, files: list[WorkspaceFile], course: CourseDep, user: CurrentUser
) -> Response:
    root = workspace_dir(user.id, _get_exercise(course, exercise_id))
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
    sandbox: SandboxDep,
    runs: RunManagerDep,
) -> RunRef:
    exercise = _get_exercise(course, exercise_id)
    run_id = runs.start(sandbox, user.id, exercise, body.mode, workspace_dir(user.id, exercise))
    return RunRef(run_id=run_id)
