import asyncio
import contextlib
import logging
from collections.abc import AsyncIterator, Iterator

import uvicorn
from fastapi import FastAPI

from app.config import get_settings
from app.content import get_course
from app.db import init_db
from app.deps import get_sandbox
from app.llm.proxy import proxy_app
from app.routers import course, debug, exercises, profile, runs

log = logging.getLogger("academy")


class _EmbeddedServer(uvicorn.Server):
    """A second uvicorn server inside the main one; leaves signal handling to the main server."""

    @contextlib.contextmanager
    def capture_signals(self) -> Iterator[None]:
        yield


async def _start_llm_proxy() -> tuple[_EmbeddedServer, asyncio.Task[None]]:
    s = get_settings()
    server = _EmbeddedServer(
        uvicorn.Config(proxy_app, host=s.llm_proxy_host, port=s.llm_proxy_port, log_level="warning")
    )
    task = asyncio.create_task(server.serve())
    while not server.started and not task.done():
        await asyncio.sleep(0.05)
    if task.done():
        task.result()  # re-raise startup failure (e.g. port in use)
    log.warning("LLM proxy listening on %s:%s", s.llm_proxy_host, s.llm_proxy_port)
    return server, task


@contextlib.asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    init_db()
    get_course()  # load and validate content up front: broken content fails at startup
    sandbox = app.dependency_overrides.get(get_sandbox, get_sandbox)()
    try:
        await sandbox.prepare()
    except Exception as e:  # e.g. Docker/Podman not running: the API still works
        log.warning("Sandbox not ready, runs will fail until it is: %s", e)

    proxy = await _start_llm_proxy() if get_settings().llm_proxy_enabled else None
    yield
    if proxy:
        server, task = proxy
        server.should_exit = True
        await task


app = FastAPI(title="Agents Academy API", version="0.1.0", lifespan=lifespan)
app.include_router(profile.router, prefix="/api")
app.include_router(course.router, prefix="/api")
app.include_router(exercises.router, prefix="/api")
app.include_router(runs.router, prefix="/api")
app.include_router(debug.router, prefix="/api")


@app.get("/api/health")
def health() -> dict[str, str]:
    return {"status": "ok"}
