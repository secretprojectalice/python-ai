"""Persists proxied LLM calls as trace spans, streams them live, and checks the monthly budget."""

from datetime import UTC, datetime
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db import get_engine
from app.llm.pricing import Usage, cost_usd
from app.models import LlmCall, Run, User
from app.runs import get_run_manager
from app.schemas import RunEvent, RunTotals, TraceSpan

MAX_PAYLOAD_CHARS = 200_000


def _aware(dt: datetime) -> datetime:
    return dt if dt.tzinfo else dt.replace(tzinfo=UTC)  # SQLite returns naive UTC datetimes


def to_span(row: LlmCall, run_started: datetime) -> TraceSpan:
    return TraceSpan(
        id=row.id,
        endpoint=row.endpoint,
        model=row.model,
        start_ms=max(0, int((_aware(row.started_at) - _aware(run_started)).total_seconds() * 1000)),
        duration_ms=row.duration_ms,
        status_code=row.status_code,
        input_tokens=row.input_tokens,
        output_tokens=row.output_tokens,
        cache_read_tokens=row.cache_read_tokens,
        cache_write_tokens=row.cache_write_tokens,
        cost_usd=row.cost_usd,
        stop_reason=row.stop_reason,
        tool_uses=row.tool_uses,
        request=row.request,
        response=row.response,
    )


def run_trace(session: Session, run: Run) -> tuple[list[TraceSpan], RunTotals]:
    rows = session.scalars(select(LlmCall).where(LlmCall.run_id == run.id).order_by(LlmCall.id))
    spans = [to_span(r, run.created_at) for r in rows]
    totals = RunTotals(
        llm_calls=len(spans),
        input_tokens=sum(
            s.input_tokens + s.cache_read_tokens + s.cache_write_tokens for s in spans
        ),
        output_tokens=sum(s.output_tokens for s in spans),
        cost_usd=round(sum(s.cost_usd or 0 for s in spans), 6),
    )
    return spans, totals


def month_spend(session: Session, user_id: int) -> float:
    month_start = datetime.now(UTC).replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    total = session.scalar(
        select(func.coalesce(func.sum(LlmCall.cost_usd), 0.0)).where(
            LlmCall.user_id == user_id, LlmCall.started_at >= month_start
        )
    )
    return float(total or 0.0)


def _clip(payload: dict[str, Any] | None) -> dict[str, Any] | None:
    if payload is None:
        return None
    import json

    text = json.dumps(payload)
    if len(text) <= MAX_PAYLOAD_CHARS:
        return payload
    return {"truncated": True, "preview": text[:MAX_PAYLOAD_CHARS]}


async def record_call(
    *,
    run_id: str,
    user_id: int,
    endpoint: str,
    model: str | None,
    started_at: datetime,
    duration_ms: int,
    status_code: int,
    usage: Usage,
    request: dict[str, Any] | None,
    response: dict[str, Any] | None,
) -> None:
    content = (response or {}).get("content") or []
    tool_uses = [
        b.get("name", "?") for b in content if isinstance(b, dict) and b.get("type") == "tool_use"
    ]
    with Session(get_engine()) as session:
        run = session.get(Run, run_id)
        user = session.get(User, user_id)
        assert run is not None and user is not None
        spend_before = month_spend(session, user_id)
        row = LlmCall(
            run_id=run_id,
            user_id=user_id,
            endpoint=endpoint,
            model=model,
            started_at=started_at,
            duration_ms=duration_ms,
            status_code=status_code,
            input_tokens=usage.input_tokens,
            output_tokens=usage.output_tokens,
            cache_read_tokens=usage.cache_read_tokens,
            cache_write_tokens=usage.cache_write_tokens,
            cost_usd=cost_usd(model, usage) if endpoint == "messages" else 0.0,
            stop_reason=(response or {}).get("stop_reason"),
            tool_uses=tool_uses,
            request=_clip(request),
            response=_clip(response),
        )
        session.add(row)
        session.commit()
        span = to_span(row, run.created_at)
        budget = user.monthly_budget_usd
        spend_after = spend_before + (row.cost_usd or 0.0)

    live = get_run_manager().live.get(run_id)
    if live is None:
        return
    await live.publish(RunEvent(type="trace", span=span))
    if budget is not None and spend_before < budget <= spend_after:
        await live.publish(
            RunEvent(
                type="warning",
                text=f"Monthly LLM budget of ${budget:.2f} reached "
                f"(spent ${spend_after:.4f} this month). Calls still go through.",
            )
        )
