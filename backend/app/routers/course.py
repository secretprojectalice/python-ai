import random
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy import select

from app.content import Course, LessonDef, QuizDef, QuizOptionDef, QuizQuestionDef, get_course
from app.deps import CurrentUser, SessionDep
from app.models import LessonProgress, QuizAttempt, Run, User
from app.schemas import (
    ItemStatus,
    Lesson,
    LessonOutline,
    ModuleSummary,
    Quiz,
    QuizAnswer,
    QuizAnswered,
    QuizFeedback,
    QuizOption,
    QuizQuestion,
)

router = APIRouter(tags=["course"])
CourseDep = Annotated[Course, Depends(get_course)]


def shuffled_options(user_id: int, quiz_id: str, question: QuizQuestionDef) -> list[QuizOptionDef]:
    """Options in a per-learner, per-question order that stays the same on every visit.

    Authors tend to write the correct option first; shuffling keeps the position from
    giving the answer away. Grading uses option ids, so the order doesn't matter there.
    """
    options = list(question.options)
    random.Random(f"{user_id}:{quiz_id}:{question.id}").shuffle(options)
    return options


def _lesson_statuses(course: Course, user: User, session: SessionDep) -> dict[str, ItemStatus]:
    """completed = marked done; in_progress = quiz answered or exercise run; else not_started."""
    completed = set(
        session.scalars(select(LessonProgress.lesson_id).where(LessonProgress.user_id == user.id))
    )
    started = set(
        session.scalars(select(QuizAttempt.quiz_id).where(QuizAttempt.user_id == user.id))
    )
    for exercise_id in session.scalars(
        select(Run.exercise_id).where(Run.user_id == user.id).distinct()
    ):
        exercise = course.exercise(exercise_id)
        if exercise is not None:
            started.add(exercise.lesson)
    statuses: dict[str, ItemStatus] = {}
    for lesson_id in completed | started:
        statuses[lesson_id] = (
            ItemStatus.completed if lesson_id in completed else ItemStatus.in_progress
        )
    return statuses


def _rollup(statuses: list[ItemStatus]) -> ItemStatus:
    if statuses and all(s is ItemStatus.completed for s in statuses):
        return ItemStatus.completed
    if any(s is not ItemStatus.not_started for s in statuses):
        return ItemStatus.in_progress
    return ItemStatus.not_started


def _get_lesson(course: Course, lesson_id: str) -> LessonDef:
    lesson = course.lesson(lesson_id)
    if lesson is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Lesson not found.")
    return lesson


def _get_quiz(course: Course, quiz_id: str) -> QuizDef:
    quiz = course.quiz(quiz_id)
    if quiz is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Quiz not found.")
    return quiz


@router.get("/modules")
def list_modules(course: CourseDep, user: CurrentUser, session: SessionDep) -> list[ModuleSummary]:
    statuses = _lesson_statuses(course, user, session)
    result = []
    for m in course.modules:
        outlines = [
            LessonOutline(
                id=x.id,
                title=x.title,
                minutes=x.minutes,
                status=statuses.get(x.id, ItemStatus.not_started),
            )
            for x in m.lessons
        ]
        result.append(
            ModuleSummary(
                id=m.id,
                order=m.order,
                title=m.title,
                summary=m.summary,
                optional=m.optional,
                status=_rollup([o.status for o in outlines]),
                lessons=outlines,
            )
        )
    return result


@router.get("/lessons/{lesson_id}", responses={404: {"description": "Not found"}})
def get_lesson(lesson_id: str, course: CourseDep, user: CurrentUser, session: SessionDep) -> Lesson:
    lesson = _get_lesson(course, lesson_id)
    prev_id, next_id = course.neighbours(lesson_id)
    return Lesson(
        id=lesson.id,
        module_id=lesson.module_id,
        title=lesson.title,
        minutes=lesson.minutes,
        markdown=lesson.markdown,
        status=_lesson_statuses(course, user, session).get(lesson.id, ItemStatus.not_started),
        quiz_id=lesson.quiz.id if lesson.quiz else None,
        exercise_ids=lesson.exercise_ids,
        prev_lesson_id=prev_id,
        next_lesson_id=next_id,
    )


@router.post("/lessons/{lesson_id}/complete", status_code=status.HTTP_204_NO_CONTENT)
def complete_lesson(
    lesson_id: str, course: CourseDep, user: CurrentUser, session: SessionDep
) -> Response:
    _get_lesson(course, lesson_id)
    exists = session.scalars(
        select(LessonProgress).where(
            LessonProgress.user_id == user.id, LessonProgress.lesson_id == lesson_id
        )
    ).first()
    if exists is None:
        session.add(LessonProgress(user_id=user.id, lesson_id=lesson_id))
        session.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/quizzes/{quiz_id}", responses={404: {"description": "Not found"}})
def get_quiz(quiz_id: str, course: CourseDep, user: CurrentUser, session: SessionDep) -> Quiz:
    quiz = _get_quiz(course, quiz_id)
    attempts = session.scalars(
        select(QuizAttempt)
        .where(QuizAttempt.user_id == user.id, QuizAttempt.quiz_id == quiz_id)
        .order_by(QuizAttempt.id)
    ).all()
    # Per question: a correct attempt wins (it's final in the UI), otherwise the latest one.
    last: dict[str, QuizAttempt] = {}
    for attempt in attempts:
        current = last.get(attempt.question_id)
        if current is None or not current.correct:
            last[attempt.question_id] = attempt

    def answered(q: QuizQuestionDef) -> QuizAnswered | None:
        attempt = last.get(q.id)
        if attempt is None:
            return None
        return QuizAnswered(
            selected=attempt.selected,
            correct=attempt.correct,
            explanation=q.explanation,
            correct_option_ids=q.correct,
        )

    return Quiz(
        id=quiz.id,
        questions=[
            QuizQuestion(
                id=q.id,
                type=q.type,
                prompt=q.prompt,
                options=[
                    QuizOption(id=o.id, text=o.text) for o in shuffled_options(user.id, quiz.id, q)
                ],
                last_answer=answered(q),
            )
            for q in quiz.questions
        ],
    )


@router.post(
    "/quizzes/{quiz_id}/answers",
    responses={404: {"description": "Quiz or question not found"}},
)
def answer_quiz(
    quiz_id: str, answer: QuizAnswer, course: CourseDep, user: CurrentUser, session: SessionDep
) -> QuizFeedback:
    question = _get_quiz(course, quiz_id).question(answer.question_id)
    if question is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Question not found.")
    if not set(answer.selected) <= {o.id for o in question.options}:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Unknown option id.")
    if question.type != "multi" and len(answer.selected) != 1:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Select exactly one option.")

    correct = set(answer.selected) == set(question.correct)
    session.add(
        QuizAttempt(
            user_id=user.id,
            quiz_id=quiz_id,
            question_id=question.id,
            selected=answer.selected,
            correct=correct,
        )
    )
    session.commit()
    return QuizFeedback(
        correct=correct, explanation=question.explanation, correct_option_ids=question.correct
    )
