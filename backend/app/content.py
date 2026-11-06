"""Loads and validates course content from the `content/` directory (see content/README.md)."""

import re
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


class ExerciseDef(BaseModel):
    id: str
    lesson: str  # lesson id
    title: str
    markdown: str
    kind: Literal["exercise", "project_step"] = "exercise"
    entrypoint: str = "main.py"
    timeout_s: int = 120
    hints: list[str] = []
    previous: str | None = None  # project_step: the step whose result this one builds on
    uses_search: bool = False  # Run warns when the learner has no Tavily key (corpus fallback)
    dir: Path  # exercises/<slug>/ with starter/, solution/, tests/, fixtures/

    @property
    def starter_dir(self) -> Path:
        return self.dir / "starter"

    @property
    def solution_dir(self) -> Path:
        return self.dir / "solution"

    @property
    def tests_dir(self) -> Path:
        return self.dir / "tests"

    @property
    def has_tests(self) -> bool:
        return self.tests_dir.is_dir()

    @property
    def fixtures_dir(self) -> Path:
        return self.dir / "fixtures"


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
    exercises: list[ExerciseDef] = []


CORPUS_ID = re.compile(r"[a-z0-9]+(-[a-z0-9]+)*")


class CorpusDoc(BaseModel):
    """One article of the shared corpus: content/corpus/<id>.md, mounted read-only at /corpus."""

    id: str  # the filename stem
    title: str
    tags: list[str] = []
    markdown: str


class Course(BaseModel):
    modules: list[ModuleDef]
    corpus_dir: Path | None = None
    corpus: list[CorpusDoc] = []

    @property
    def lessons(self) -> list[LessonDef]:
        """All lessons in the suggested learning order."""
        return [lesson for m in self.modules for lesson in m.lessons]

    def lesson(self, lesson_id: str) -> LessonDef | None:
        return next((x for x in self.lessons if x.id == lesson_id), None)

    def quiz(self, quiz_id: str) -> QuizDef | None:
        return next((x.quiz for x in self.lessons if x.quiz and x.quiz.id == quiz_id), None)

    def exercise(self, exercise_id: str) -> ExerciseDef | None:
        return next((e for m in self.modules for e in m.exercises if e.id == exercise_id), None)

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
        ex_meta, ex_body = _read_frontmatter(ex_file)
        exercise = ExerciseDef(**ex_meta, markdown=ex_body, dir=ex_file.parent)
        if not exercise.starter_dir.is_dir():
            raise ContentError(f"{ex_file.parent}: missing starter/")
        module.exercises.append(exercise)
        exercises.setdefault(exercise.lesson, []).append(exercise.id)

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


def load_corpus(corpus_dir: Path) -> list[CorpusDoc]:
    docs = []
    for path in sorted(corpus_dir.glob("*.md")):
        if not CORPUS_ID.fullmatch(path.stem):
            raise ContentError(f"{path}: corpus file names must be lowercase-with-dashes")
        meta, body = _read_frontmatter(path)
        if not body:
            raise ContentError(f"{path}: empty article")
        try:
            docs.append(CorpusDoc(**meta, id=path.stem, markdown=body))
        except ValidationError as e:
            raise ContentError(f"{path}: {e}") from e
    if not docs:
        raise ContentError(f"{corpus_dir}: the corpus has no articles")
    return docs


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
    all_exercises = {e.id: e for m in modules for e in m.exercises}
    if len(all_exercises) != sum(len(m.exercises) for m in modules):
        raise ContentError("duplicate exercise ids")
    for ex in all_exercises.values():
        if ex.previous is None:
            continue
        prev = all_exercises.get(ex.previous)
        if ex.kind != "project_step" or prev is None or prev.kind != "project_step":
            raise ContentError(f"{ex.id}: 'previous' must link two existing project steps")
    corpus_dir = content_dir / "corpus"
    if not corpus_dir.is_dir():
        return Course(modules=modules)
    return Course(modules=modules, corpus_dir=corpus_dir, corpus=load_corpus(corpus_dir))


@lru_cache
def get_course() -> Course:
    return load_course(get_settings().content_dir)
