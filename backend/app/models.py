from datetime import UTC, datetime

from sqlalchemy import JSON, ForeignKey, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.catalog import DEFAULT_MODEL
from app.db import Base


def _now() -> datetime:
    return datetime.now(UTC)


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    display_name: Mapped[str] = mapped_column(default="Learner")
    role: Mapped[str] = mapped_column(default="learner")  # learner | mentor (facilitated mode)
    onboarding_completed: Mapped[bool] = mapped_column(default=False)
    model: Mapped[str] = mapped_column(default=DEFAULT_MODEL)
    monthly_budget_usd: Mapped[float | None] = mapped_column(default=None)
    created_at: Mapped[datetime] = mapped_column(default=_now)

    api_keys: Mapped[list["ApiKey"]] = relationship(
        back_populates="user", cascade="all, delete-orphan"
    )


class ApiKey(Base):
    __tablename__ = "api_keys"
    __table_args__ = (UniqueConstraint("user_id", "provider"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    provider: Mapped[str]  # anthropic | tavily
    ciphertext: Mapped[bytes]  # Fernet-encrypted key; plaintext is never stored
    last4: Mapped[str]
    updated_at: Mapped[datetime] = mapped_column(default=_now, onupdate=_now)

    user: Mapped[User] = relationship(back_populates="api_keys")


class LessonProgress(Base):
    __tablename__ = "lesson_progress"
    __table_args__ = (UniqueConstraint("user_id", "lesson_id"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    lesson_id: Mapped[str]
    completed_at: Mapped[datetime] = mapped_column(default=_now)


class Run(Base):
    __tablename__ = "runs"

    id: Mapped[str] = mapped_column(primary_key=True)  # uuid hex
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    exercise_id: Mapped[str]
    mode: Mapped[str]  # run | check
    status: Mapped[str]  # queued | running | succeeded | failed | timed_out
    exit_code: Mapped[int | None] = mapped_column(default=None)
    stdout: Mapped[str] = mapped_column(default="")
    stderr: Mapped[str] = mapped_column(default="")
    tests: Mapped[list[dict[str, object]]] = mapped_column(JSON, default=list)
    # sha256 of the short-lived token the sandbox uses to call the LLM proxy (run mode only)
    llm_token_hash: Mapped[str | None] = mapped_column(default=None, index=True)
    created_at: Mapped[datetime] = mapped_column(default=_now)
    finished_at: Mapped[datetime | None] = mapped_column(default=None)


class LlmCall(Base):
    """One request that went through the LLM proxy: a trace span."""

    __tablename__ = "llm_calls"

    id: Mapped[int] = mapped_column(primary_key=True)
    run_id: Mapped[str] = mapped_column(ForeignKey("runs.id"), index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    endpoint: Mapped[str]  # messages | count_tokens
    model: Mapped[str | None]
    started_at: Mapped[datetime]
    duration_ms: Mapped[int]
    status_code: Mapped[int]
    input_tokens: Mapped[int] = mapped_column(default=0)
    output_tokens: Mapped[int] = mapped_column(default=0)
    cache_read_tokens: Mapped[int] = mapped_column(default=0)
    cache_write_tokens: Mapped[int] = mapped_column(default=0)
    cost_usd: Mapped[float | None] = mapped_column(default=None)
    stop_reason: Mapped[str | None] = mapped_column(default=None)
    tool_uses: Mapped[list[str]] = mapped_column(JSON, default=list)
    request: Mapped[dict[str, object] | None] = mapped_column(JSON, default=None)
    response: Mapped[dict[str, object] | None] = mapped_column(JSON, default=None)


class ExerciseProgress(Base):
    """What can't be derived from runs: hints and solution reveals. Pass status comes from runs."""

    __tablename__ = "exercise_progress"
    __table_args__ = (UniqueConstraint("user_id", "exercise_id"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    exercise_id: Mapped[str]
    hints_unlocked: Mapped[int] = mapped_column(default=0)
    solution_revealed: Mapped[bool] = mapped_column(default=False)
    gave_up: Mapped[bool] = mapped_column(default=False)  # revealed before it was unlocked


class QuizAttempt(Base):
    """Every submitted answer is kept: feeds quiz scores and the progress dashboard."""

    __tablename__ = "quiz_attempts"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    quiz_id: Mapped[str]
    question_id: Mapped[str]
    selected: Mapped[list[str]] = mapped_column(JSON)
    correct: Mapped[bool]
    created_at: Mapped[datetime] = mapped_column(default=_now)
