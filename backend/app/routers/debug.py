"""Developer tools: reset the profile or course progress. Enabled by DEBUG_TOOLS (dev only)."""

from enum import StrEnum

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import Field
from sqlalchemy import delete, select

from app.catalog import DEFAULT_MODEL
from app.config import get_settings
from app.content import Course
from app.deps import CurrentUser, SessionDep
from app.models import ApiKey, ExerciseProgress, LessonProgress, LlmCall, QuizAttempt, Run
from app.routers.course import CourseDep
from app.schemas import ApiModel
from app.workspace import delete_workspace, workspace_path


def _require_debug_tools() -> None:
    if not get_settings().debug_tools:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Debug tools are disabled.")


router = APIRouter(prefix="/debug", tags=["debug"], dependencies=[Depends(_require_debug_tools)])


class ResetProfile(ApiModel):
    remove_keys: bool = Field(default=False, description="Also delete stored API keys")


class ResetScope(StrEnum):
    all = "all"
    module = "module"
    lesson = "lesson"


class ResetProgress(ApiModel):
    scope: ResetScope
    id: str | None = Field(default=None, description="Module or lesson id (not for scope=all)")


class ResetResult(ApiModel):
    lessons: int = Field(description="Lessons whose progress was cleared")
    exercises: int = Field(description="Exercises whose runs, hints and workspace were cleared")


@router.post("/reset-profile")
def reset_profile(body: ResetProfile, user: CurrentUser, session: SessionDep) -> dict[str, bool]:
    """Back to a fresh profile: onboarding starts again on next load. Progress is kept."""
    user.display_name = "Learner"
    user.onboarding_completed = False
    user.model = DEFAULT_MODEL
    user.monthly_budget_usd = None
    if body.remove_keys:
        session.execute(delete(ApiKey).where(ApiKey.user_id == user.id))
    session.commit()
    return {"ok": True}


def _scope(course: Course, body: ResetProgress) -> tuple[list[str], list[str]]:
    """Lesson ids and exercise ids covered by the reset."""
    if body.scope is ResetScope.all:
        lessons = [lesson.id for lesson in course.lessons]
    elif body.scope is ResetScope.module:
        module = next((m for m in course.modules if m.id == body.id), None)
        if module is None:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "Module not found.")
        lessons = [lesson.id for lesson in module.lessons]
    else:
        if body.id is None or course.lesson(body.id) is None:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "Lesson not found.")
        lessons = [body.id]
    exercises = [e.id for m in course.modules for e in m.exercises if e.lesson in lessons]
    return lessons, exercises


@router.post("/reset-progress")
def reset_progress(
    body: ResetProgress, course: CourseDep, user: CurrentUser, session: SessionDep
) -> ResetResult:
    """Clear completion, quiz attempts, runs (with their LLM traces), hints and workspaces."""
    lessons, exercises = _scope(course, body)
    uid = user.id
    run_ids = select(Run.id).where(Run.user_id == uid, Run.exercise_id.in_(exercises))
    session.execute(delete(LlmCall).where(LlmCall.run_id.in_(run_ids)))
    session.execute(delete(Run).where(Run.user_id == uid, Run.exercise_id.in_(exercises)))
    session.execute(
        delete(ExerciseProgress).where(
            ExerciseProgress.user_id == uid, ExerciseProgress.exercise_id.in_(exercises)
        )
    )
    session.execute(
        delete(LessonProgress).where(
            LessonProgress.user_id == uid, LessonProgress.lesson_id.in_(lessons)
        )
    )
    session.execute(
        delete(QuizAttempt).where(QuizAttempt.user_id == uid, QuizAttempt.quiz_id.in_(lessons))
    )
    session.commit()
    for exercise_id in exercises:
        delete_workspace(workspace_path(uid, exercise_id))
    return ResetResult(lessons=len(lessons), exercises=len(exercises))
