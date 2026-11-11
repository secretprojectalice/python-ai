# Backend

FastAPI + SQLite, managed with uv. Commands are in the root [CLAUDE.md](../CLAUDE.md).

## Data and API
- Schema changes need a migration: change `app/models.py`, then run `uv run alembic revision --autogenerate -m "what changed"` here and review the generated file. Startup runs `alembic upgrade head` (`app/db.py: migrate`). `tests/test_migrations.py` fails if models and migrations drift. SQLite batch mode is on (`render_as_batch`).
- After any schema change, run `corepack pnpm gen:api` in `frontend/` and commit both generated files.
- Endpoints that start background tasks must be `async def`, so they run on the event loop.
- Developer tools: `/api/debug/reset-profile` and `/api/debug/reset-progress` (scope all, module or lesson), gated by `DEBUG_TOOLS` (default true; off before any shared deploy). Resetting progress also deletes those runs' LLM traces, so the month-spend estimate drops too.
- Content and config load at startup: after content changes, restart the backend.

## Sandbox
- `docker run -v` silently **creates** a missing host folder (it once made empty `tests/` folders inside content). `DockerSandbox` refuses missing mount sources, and a Check on an exercise without tests fails fast (`hasTests`; the UI hides Check).
- Check failures shown to the learner are the last 40 lines of pytest's report (`--tb=short`, `failure_details` in `app/runs.py`).
- Podman: `host.containers.internal` reaches the Mac's 127.0.0.1 from the default bridge only, never from the `--internal` network. Docker Desktop: set `SANDBOX_HOST_ALIAS=host.docker.internal`.
- The gateway needs a moment to listen after `docker run -d`. `prepare()` waits for its log line.
- The gateway and network intentionally outlive the backend, so `--reload` stays fast. Clean up with `uv run python -m app.sandbox.cleanup`. Tests must call `cleanup()` with their own prefixes so they never remove the dev gateway.

## LLM and Tavily proxy
- The proxy is a second uvicorn server started in the main app's lifespan (`app/main.py`), with signal capture disabled. Unit tests set `LLM_PROXY_ENABLED=false`; `tests/test_e2e_llm.py` uses port 18001 and its own gateway.
- Current Anthropic SDKs send the key as `Authorization: Bearer`; older ones send `x-api-key`. The proxy accepts both and forwards `x-api-key`.

## Tests
- `tests/fixtures/` is excluded from pytest collection and mypy (fixture exercises contain their own hidden tests). Try the app on them with `CONTENT_DIR=tests/fixtures/content` (see README "Try it").
- `tests/test_docker_sandbox.py` is skipped unless Docker is running and the sandbox image is built.
- A fake streamed httpx response needs an async iterator as `content`; a `bytes` body is pre-read and `aiter_raw()` fails.
- There is no pytest async plugin: async tests use `asyncio.run`.
- Starlette shows a deprecation warning recommending `httpx2` for TestClient. The owner decided to stay on `httpx` for now.
