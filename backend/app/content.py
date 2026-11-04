"""Loads and validates course content from the `content/` directory (see content/README.md)."""

from functools import lru_cache
from pathlib import Path
from typing import Any, Literal

import yaml
from pydantic import BaseModel, ValidationError, model_validator

from app.config import get_settings


class ContentError(Exception):
    pass


class QuizOptionDef(BaseModel):
    id: str
    text: str


class QuizQuestionDef(BaseModel):
    id: str
    type: Literal["single", "multi", "predict_output"]
    prompt: str
    options: list[QuizOptionDef]
    correct: list[str]
    explanation: str

    @model_validator(mode="after")
    def _check_answers(self) -> "QuizQuestionDef":
        option_ids = {o.id for o in self.options}
        if len(option_ids) != len(self.options):
            raise ValueError(f"question {self.id}: duplicate option ids")
        if not self.correct or not set(self.correct) <= option_ids:
            raise ValueError(f"question {self.id}: 'correct' must list existing option ids")
        if self.type != "multi" and len(self.correct) != 1:
            raise ValueError(f"question {self.id}: '{self.type}' needs exactly one correct option")
        return self


class QuizDef(BaseModel):
    id: str
    questions: list[QuizQuestionDef]

    def question(self, question_id: str) -> QuizQuestionDef | None:
        return next((q for q in self.questions if q.id == question_id), None)


class LessonDef(BaseModel):
    id: str
    module_id: str
    title: str
    minutes: int
    markdown: str
    quiz: QuizDef | None = None
    exercise_ids: list[str] = []


class ModuleDef(BaseModel):
    id: str
    order: int
    title: str
    summary: str
    optional: bool = False
    markdown: str = ""
    lessons: list[LessonDef] = []


class Course(BaseModel):
    modules: list[ModuleDef]

    @property
    def lessons(self) -> list[LessonDef]:
        """All lessons in the suggested learning order."""
        return [lesson for m in self.modules for lesson in m.lessons]

    def lesson(self, lesson_id: str) -> LessonDef | None:
        return next((x for x in self.lessons if x.id == lesson_id), None)

    def quiz(self, quiz_id: str) -> QuizDef | None:
        return next((x.quiz for x in self.lessons if x.quiz and x.quiz.id == quiz_id), None)

    def neighbours(self, lesson_id: str) -> tuple[str | None, str | None]:
        ids = [x.id for x in self.lessons]
        i = ids.index(lesson_id)
        return (ids[i - 1] if i > 0 else None, ids[i + 1] if i + 1 < len(ids) else None)


def _read_frontmatter(path: Path) -> tuple[dict[str, Any], str]:
    text = path.read_text(encoding="utf-8")
    if not text.startswith("---\n"):
        raise ContentError(f"{path}: missing frontmatter")
    _, meta, body = text.split("---\n", 2)
    return yaml.safe_load(meta) or {}, body.strip()


def _load_module(module_dir: Path) -> ModuleDef:
    meta, body = _read_frontmatter(module_dir / "module.md")
    module = ModuleDef(**meta, markdown=body)

    exercises: dict[str, list[str]] = {}  # lesson id -> exercise ids
    for ex_file in sorted(module_dir.glob("exercises/*/exercise.md")):
        ex_meta, _ = _read_frontmatter(ex_file)
        exercises.setdefault(ex_meta["lesson"], []).append(ex_meta["id"])

    for lesson_file in sorted(module_dir.glob("lessons/*.md")):
        lesson_meta, lesson_body = _read_frontmatter(lesson_file)
        lesson_id = lesson_meta["id"]
        quiz_file = module_dir / "quizzes" / f"{lesson_file.stem}.yaml"
        quiz = (
            QuizDef(id=lesson_id, **yaml.safe_load(quiz_file.read_text(encoding="utf-8")))
            if quiz_file.exists()
            else None
        )
        module.lessons.append(
            LessonDef(
                **lesson_meta,
                module_id=module.id,
                markdown=lesson_body,
                quiz=quiz,
                exercise_ids=exercises.pop(lesson_id, []),
            )
        )
    if exercises:
        raise ContentError(f"{module_dir}: exercises reference unknown lessons {list(exercises)}")
    return module


def load_course(content_dir: Path) -> Course:
    modules: list[ModuleDef] = []
    for module_dir in sorted(p for p in content_dir.iterdir() if (p / "module.md").exists()):
        try:
            modules.append(_load_module(module_dir))
        except (ValidationError, KeyError, ValueError, yaml.YAMLError) as e:
            raise ContentError(f"{module_dir}: {e}") from e
    modules.sort(key=lambda m: m.order)

    lesson_ids = [lesson.id for m in modules for lesson in m.lessons]
    if len(set(lesson_ids)) != len(lesson_ids):
        raise ContentError("duplicate lesson ids")
    if len({m.id for m in modules}) != len(modules):
        raise ContentError("duplicate module ids")
    return Course(modules=modules)


@lru_cache
def get_course() -> Course:
    return load_course(get_settings().content_dir)
