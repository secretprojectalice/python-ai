"""LLM proxy: the only network endpoint learner code can reach.

A separate ASGI app (own port) so sandboxes can never call the platform API itself.
The sandbox sends a short-lived run token; the proxy swaps it for the learner's real key.
Besides Anthropic, it relays Tavily search (`/tavily/search`, `/tavily/extract`).
"""

import json
import time
from collections.abc import AsyncIterator
from datetime import UTC, datetime
from functools import lru_cache
from typing import Annotated, Any

import httpx
from fastapi import Depends, FastAPI, Request
from fastapi.responses import JSONResponse, Response, StreamingResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from app import crypto
from app.config import get_settings
from app.db import get_session
from app.llm.pricing import Usage
from app.llm.stream import StreamAccumulator, usage_from
from app.llm.tracing import record_call
from app.models import ApiKey, Run
from app.runs import hash_token
from app.schemas import Provider, RunStatus

FORWARD_HEADERS = ("anthropic-version", "anthropic-beta", "content-type", "accept")
RETURN_HEADERS = ("content-type", "request-id", "retry-after")
ENDPOINTS = {"messages": "/v1/messages", "count_tokens": "/v1/messages/count_tokens"}

proxy_app = FastAPI(title="Agents Academy LLM proxy", docs_url=None, redoc_url=None)


@lru_cache
def _shared_client() -> httpx.AsyncClient:
    return httpx.AsyncClient(timeout=httpx.Timeout(600, connect=10))


def get_upstream() -> httpx.AsyncClient:
    return _shared_client()


Upstream = Annotated[httpx.AsyncClient, Depends(get_upstream)]
SessionDep = Annotated[Session, Depends(get_session)]


def _error(status: int, kind: str, message: str) -> JSONResponse:
    """Same shape as Anthropic API errors, so the SDK in the sandbox raises a typed error."""
    return JSONResponse(
        {"type": "error", "error": {"type": kind, "message": message}}, status_code=status
    )


def _run_token(request: Request) -> str | None:
    # Current SDKs send `Authorization: Bearer <key>`; older ones send `x-api-key`.
    auth = request.headers.get("authorization", "")
    if auth.lower().startswith("bearer "):
        return auth[7:].strip()
    return request.headers.get("x-api-key")


def _authorize(
    request: Request, session: Session, provider: Provider
) -> tuple[str, int, str] | str:
    """(run id, user id, real key) for a live run's token, or an error message."""
    token = _run_token(request)
    run = (
        session.scalars(select(Run).where(Run.llm_token_hash == hash_token(token))).first()
        if token
        else None
    )
    if run is None or run.status not in (RunStatus.queued.value, RunStatus.running.value):
        return "Invalid or expired run token."
    key_row = session.scalars(
        select(ApiKey).where(ApiKey.user_id == run.user_id, ApiKey.provider == provider.value)
    ).first()
    if key_row is None:
        name = "Anthropic" if provider is Provider.anthropic else "Tavily"
        return f"No {name} API key in your profile. Add one first."
    found = (run.id, run.user_id, crypto.decrypt(key_row.ciphertext))
    session.close()  # don't hold a DB connection during a slow upstream call
    return found


async def _proxy(
    endpoint: str, request: Request, session: Session, upstream: httpx.AsyncClient
) -> Response:
    found = _authorize(request, session, Provider.anthropic)
    if isinstance(found, str):
        return _error(401, "authentication_error", found)
    run_id, user_id, real_key = found

    body = await request.body()
    try:
        payload: dict[str, Any] | None = json.loads(body)
    except ValueError:
        payload = None
    model = payload.get("model") if isinstance(payload, dict) else None
    streaming = bool(isinstance(payload, dict) and payload.get("stream"))

    headers = {h: v for h in FORWARD_HEADERS if (v := request.headers.get(h))}
    headers["x-api-key"] = real_key
    url = get_settings().anthropic_api_url.rstrip("/") + ENDPOINTS[endpoint]
    started_at, t0 = datetime.now(UTC), time.monotonic()
    upstream_response = await upstream.send(
        upstream.build_request("POST", url, headers=headers, content=body), stream=True
    )
    out_headers = {h: v for h in RETURN_HEADERS if (v := upstream_response.headers.get(h))}

    async def record(usage: Usage, response: dict[str, Any] | None) -> None:
        await record_call(
            run_id=run_id,
            user_id=user_id,
            endpoint=endpoint,
            model=model,
            started_at=started_at,
            duration_ms=int((time.monotonic() - t0) * 1000),
            status_code=upstream_response.status_code,
            usage=usage,
            request=payload,
            response=response,
        )

    if streaming and upstream_response.status_code == 200:
        accumulator = StreamAccumulator()

        async def relay() -> AsyncIterator[bytes]:
            try:
                async for chunk in upstream_response.aiter_raw():
                    accumulator.feed(chunk)
                    yield chunk
            finally:
                await upstream_response.aclose()
                await record(accumulator.usage, accumulator.result())

        return StreamingResponse(relay(), status_code=200, headers=out_headers)

    data = await upstream_response.aread()
    await upstream_response.aclose()
    try:
        parsed = json.loads(data)
    except ValueError:
        parsed = None
    usage = usage_from(parsed.get("usage") or {}) if isinstance(parsed, dict) else Usage()
    await record(usage, parsed if isinstance(parsed, dict) else None)
    return Response(data, status_code=upstream_response.status_code, headers=out_headers)


@proxy_app.post("/v1/messages")
async def messages(request: Request, session: SessionDep, upstream: Upstream) -> Response:
    return await _proxy("messages", request, session, upstream)


@proxy_app.post("/v1/messages/count_tokens")
async def count_tokens(request: Request, session: SessionDep, upstream: Upstream) -> Response:
    return await _proxy("count_tokens", request, session, upstream)


def _tavily_error(status: int, message: str) -> JSONResponse:
    """Same shape as Tavily's own errors."""
    return JSONResponse({"detail": {"error": message}}, status_code=status)


async def _proxy_tavily(
    endpoint: str, request: Request, session: Session, upstream: httpx.AsyncClient
) -> Response:
    found = _authorize(request, session, Provider.tavily)
    if isinstance(found, str):
        return _tavily_error(401, found)
    run_id, user_id, real_key = found
    body = await request.body()
    try:
        payload: dict[str, Any] | None = json.loads(body)
    except ValueError:
        payload = None
    url = f"{get_settings().tavily_api_url.rstrip('/')}/{endpoint}"
    headers = {"content-type": "application/json", "authorization": f"Bearer {real_key}"}
    started_at, t0 = datetime.now(UTC), time.monotonic()
    upstream_response = await upstream.post(url, headers=headers, content=body)
    try:
        parsed = upstream_response.json()
    except ValueError:
        parsed = None
    await record_call(
        run_id=run_id,
        user_id=user_id,
        endpoint=f"tavily_{endpoint}",
        model=None,
        started_at=started_at,
        duration_ms=int((time.monotonic() - t0) * 1000),
        status_code=upstream_response.status_code,
        usage=Usage(),
        request=payload if isinstance(payload, dict) else None,
        response=parsed if isinstance(parsed, dict) else None,
    )
    out_headers = {h: v for h in RETURN_HEADERS if (v := upstream_response.headers.get(h))}
    return Response(
        upstream_response.content, status_code=upstream_response.status_code, headers=out_headers
    )


@proxy_app.post("/tavily/search")
async def tavily_search(request: Request, session: SessionDep, upstream: Upstream) -> Response:
    return await _proxy_tavily("search", request, session, upstream)


@proxy_app.post("/tavily/extract")
async def tavily_extract(request: Request, session: SessionDep, upstream: Upstream) -> Response:
    return await _proxy_tavily("extract", request, session, upstream)
