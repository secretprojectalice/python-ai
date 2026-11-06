"""API request/response models. FastAPI generates the OpenAPI contract from these."""

from enum import StrEnum
from typing import Any

from pydantic import BaseModel, ConfigDict, Field
from pydantic.alias_generators import to_camel


class ApiModel(BaseModel):
    """camelCase on the wire, snake_case in Python."""

    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True)


class Provider(StrEnum):
    anthropic = "anthropic"
    tavily = "tavily"


class Role(StrEnum):
    learner = "learner"
    mentor = "mentor"


class ModelInfo(ApiModel):
    id: str
    name: str
    note: str


class ApiKeyStatus(ApiModel):
    provider: Provider
    configured: bool
    masked: str | None = Field(default=None, examples=["…a1b2"])


class ApiKeyIn(ApiModel):
    key: str = Field(min_length=1)


class Profile(ApiModel):
    display_name: str
    role: Role
    onboarding_completed: bool
    model: str
    monthly_budget_usd: float | None = Field(description="Soft warning threshold, per month")
    month_spend_usd: float = Field(description="Estimated LLM spend this calendar month (UTC)")
    keys: list[ApiKeyStatus]


class ProfileUpdate(ApiModel):
    display_name: str | None = Field(default=None, min_length=1)
    onboarding_completed: bool | None = None
    model: str | None = None
    monthly_budget_usd: float | None = Field(default=None, ge=0)


# ---------- Course ----------
class ItemStatus(StrEnum):
    not_started = "not_started"
    in_progress = "in_progress"
    completed = "completed"


class LessonOutline(ApiModel):
    id: str
    title: str
    minutes: int
    status: ItemStatus


class ModuleSummary(ApiModel):
    id: str
    order: int
    title: str
    summary: str
    optional: bool
    status: ItemStatus
    lessons: list[LessonOutline]


class Lesson(ApiModel):
    id: str
    module_id: str
    title: str
    minutes: int
    markdown: str
    status: ItemStatus
    quiz_id: str | None
    exercise_ids: list[str]
    prev_lesson_id: str | None
    next_lesson_id: str | None


# ---------- Quizzes ----------
class QuizOption(ApiModel):
    id: str
    text: str


class QuizQuestion(ApiModel):
    id: str
    type: str = Field(examples=["single", "multi", "predict_output"])
    prompt: str = Field(description="Markdown; may contain a code block")
    options: list[QuizOption]
    last_answer: "QuizAnswered | None" = Field(
        default=None,
        description="The learner's earlier answer: a correct one if any, else the latest. "
        "Null when unanswered (then nothing about the solution is revealed).",
    )


class Quiz(ApiModel):
    """Public view: correct answers are never included."""

    id: str
    questions: list[QuizQuestion]


class QuizAnswer(ApiModel):
    question_id: str
    selected: list[str] = Field(min_length=1, description="Option ids")


class QuizFeedback(ApiModel):
    correct: bool
    explanation: str
    correct_option_ids: list[str]


class QuizAnswered(QuizFeedback):
    selected: list[str]


# ---------- Exercises & runs ----------
class WorkspaceFile(ApiModel):
    path: str = Field(examples=["main.py"])
    content: str


class RunMode(StrEnum):
    run = "run"  # execute the entrypoint live
    check = "check"  # run hidden tests


class RunStatus(StrEnum):
    queued = "queued"
    running = "running"
    succeeded = "succeeded"
    failed = "failed"
    timed_out = "timed_out"


class RunCreate(ApiModel):
    mode: RunMode


class RunRef(ApiModel):
    run_id: str


class TestResult(ApiModel):
    __test__ = False  # not a pytest test class

    name: str
    passed: bool
    message: str | None = None


class TraceSpan(ApiModel):
    """One LLM call made by learner code through the platform proxy."""

    id: int
    kind: str = Field(default="llm_call", examples=["llm_call"])
    endpoint: str = Field(examples=["messages", "count_tokens"])
    model: str | None
    start_ms: int = Field(description="Offset from run start")
    duration_ms: int
    status_code: int
    input_tokens: int
    output_tokens: int
    cache_read_tokens: int
    cache_write_tokens: int
    cost_usd: float | None = Field(description="Estimate; null for unknown models")
    stop_reason: str | None
    tool_uses: list[str] = Field(description="Names of tools the model asked to call")
    request: dict[str, Any] | None = Field(description="Request body sent by learner code")
    response: dict[str, Any] | None = Field(description="Response (rebuilt when streamed)")


class RunTotals(ApiModel):
    llm_calls: int = 0
    input_tokens: int = 0
    output_tokens: int = 0
    cost_usd: float = 0.0


class Run(ApiModel):
    id: str
    exercise_id: str
    mode: RunMode
    status: RunStatus
    exit_code: int | None
    stdout: str
    stderr: str
    tests: list[TestResult]
    trace: list[TraceSpan]
    totals: RunTotals


class RunEvent(ApiModel):
    """One Server-Sent Event. `type` decides which other fields are set."""

    type: str = Field(examples=["stdout", "stderr", "test", "trace", "warning", "done"])
    text: str | None = None
    result: TestResult | None = None
    span: TraceSpan | None = None
    status: RunStatus | None = None
    exit_code: int | None = None


class ExerciseKind(StrEnum):
    exercise = "exercise"
    project_step = "project_step"  # a step of the running Research Assistant project


class ExerciseStatus(StrEnum):
    not_started = "not_started"
    in_progress = "in_progress"
    passed = "passed"


class Hint(ApiModel):
    index: int
    markdown: str


class Exercise(ApiModel):
    id: str
    lesson_id: str
    title: str
    markdown: str
    kind: ExerciseKind
    entrypoint: str
    has_tests: bool = Field(description="False: only Run is available, there is nothing to Check")
    uses_search: bool = Field(
        description="Searches the web with Tavily, or the corpus without a key"
    )
    status: ExerciseStatus
    attempts: int = Field(description="Completed check runs")
    failed_checks: int
    hints_total: int
    hints_unlocked: list[Hint]
    solution_unlocked: bool = Field(
        description="After a pass, after N failed checks, or once revealed"
    )
    solution_revealed: bool
    gave_up: bool


class SolutionRequest(ApiModel):
    give_up: bool = Field(default=False, description="Reveal even though it is still locked")


QuizQuestion.model_rebuild()
