from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.content import get_course
from app.db import init_db
from app.routers import course, exercises, profile, runs


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    init_db()
    get_course()  # load and validate content up front: broken content fails at startup
    yield


app = FastAPI(title="Agents Academy API", version="0.1.0", lifespan=lifespan)
app.include_router(profile.router, prefix="/api")
app.include_router(course.router, prefix="/api")
app.include_router(exercises.router, prefix="/api")
app.include_router(runs.router, prefix="/api")


@app.get("/api/health")
def health() -> dict[str, str]:
    return {"status": "ok"}
