from collections.abc import AsyncIterator
from typing import Any

from fastapi import APIRouter, HTTPException, status
from fastapi.responses import StreamingResponse

from app.deps import CurrentUser, RunManagerDep, SessionDep
from app.llm.tracing import run_trace
from app.models import Run as RunRow
from app.schemas import Run, RunEvent, RunMode, RunStatus, TestResult

router = APIRouter(prefix="/runs", tags=["runs"])
NOT_FOUND: dict[int | str, dict[str, Any]] = {404: {"description": "Run not found"}}


def _get_row(run_id: str, user: CurrentUser, session: SessionDep) -> RunRow:
    row = session.get(RunRow, run_id)
    if row is None or row.user_id != user.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Run not found.")
    return row


def _to_schema(row: RunRow, session: SessionDep) -> Run:
    trace, totals = run_trace(session, row)
    return Run(
        id=row.id,
        exercise_id=row.exercise_id,
        mode=RunMode(row.mode),
        status=RunStatus(row.status),
        exit_code=row.exit_code,
        stdout=row.stdout,
        stderr=row.stderr,
        tests=[TestResult.model_validate(t) for t in row.tests],
        trace=trace,
        totals=totals,
    )


@router.get("/{run_id}", responses=NOT_FOUND)
def get_run(run_id: str, user: CurrentUser, session: SessionDep) -> Run:
    return _to_schema(_get_row(run_id, user, session), session)


def _replay(run: Run) -> list[RunEvent]:
    """Events for a run that is no longer in memory (e.g. after a restart)."""
    events = [
        RunEvent(type=t, text=x) for t, x in (("stdout", run.stdout), ("stderr", run.stderr)) if x
    ]
    events += [RunEvent(type="trace", span=span) for span in run.trace]
    events += [RunEvent(type="test", result=r) for r in run.tests]
    return [*events, RunEvent(type="done", status=run.status, exit_code=run.exit_code)]


@router.get(
    "/{run_id}/events",
    responses={
        **NOT_FOUND,
        200: {
            "model": RunEvent,  # documents the event shape in the API contract
            "description": "Server-Sent Events; each `data:` line is one RunEvent as JSON",
            "content": {"text/event-stream": {}},
        },
    },
    response_class=StreamingResponse,
)
def run_events(
    run_id: str, user: CurrentUser, session: SessionDep, runs: RunManagerDep
) -> StreamingResponse:
    """Server-Sent Events: each `data:` line is a RunEvent JSON. Replays from the start."""
    row = _get_row(run_id, user, session)
    live = runs.live.get(run_id)
    snapshot = None if live else _replay(_to_schema(row, session))

    async def stream() -> AsyncIterator[str]:
        events = live.follow() if live else _iterate(snapshot or [])
        async for event in events:
            yield f"data: {event.model_dump_json(by_alias=True, exclude_none=True)}\n\n"

    return StreamingResponse(stream(), media_type="text/event-stream")


async def _iterate(events: list[RunEvent]) -> AsyncIterator[RunEvent]:
    for event in events:
        yield event
