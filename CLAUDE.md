# CLAUDE.md

Learning platform for AI agent development in Python. The source of truth is [docs/product-brief.md](docs/product-brief.md); read it before making scope decisions.

## Working agreement
- Be clear and concise. Prefer more short iterations over long text.
- Deliver one small, reviewable step at a time on `main` (no branches). Stop after each step for the owner's review.
- Commit only when asked. Local git only, no remote or CI yet.
- Gate commits on real exit codes: never `pytest ... | tail && git commit` (the pipe hides failures; this once let a failing commit through).
- Update this file and the brief whenever a decision changes.

## Current status
- [x] Brainstorm and product brief
- [x] Step 1: repo skeleton
- [x] Step 2: backend. Sub-steps: 2a data and profile/keys ✅ · 2b content and lesson/quiz APIs ✅ · 2c-1 sandbox and runs ✅ · 2c-2 exercise workflow ✅ · 2d-1 LLM proxy, tokens, traces, budget ✅ · 2d-2 gateway network, proxy port, end-to-end demo, cleanup ✅
- [x] Step 3: frontend. Sub-steps: 3a shell, onboarding, lesson reader, quiz, dev tools ✅ · 3b exercise page: editor, runs, tests, trace panel ✅
- [x] Step 4: Module 0. Sub-steps: 4a Alembic migrations ✅ · 4b content check command ✅ · 4c Module 0 lesson plan ✅ · 4d Module 0 content: 0.0 + 0.1 ✅ · 0.2 ✅ · 0.3 ✅ · 0.4 ✅ · 0.5 ✅ · 0.6 ✅
- [x] Step 5: Module 1. Sub-steps: 5a lesson plan ✅ (in the brief) · 5b `AGENT_MODEL` in run env ✅ · 5c lesson 1.1 ✅ · 5d lesson 1.2 ✅ · 5e lesson 1.3 ✅ · 5f lesson 1.4 ✅ · 5g project step P1 ✅
- [ ] Step 6: Module 2. Sub-steps: 6a corpus ✅ · 6b-1 Tavily through the proxy (backend) ✅ · 6b-2 no-key hint on the exercise page ✅ · 6c lesson 2.1 ✅ · 6d lesson 2.2 ✅ · 6e lesson 2.3 ✅ · 6f lesson 2.4 ✅ · 6g lesson 2.5 · 6h project step P2

## Key decisions (summary)
- MVP: self-study, single implicit user (`users.role` reserved for mentor mode later).
- Onboarding: name, model and budget, then the Anthropic key. Tavily is configured on the profile page only.
- Stack: FastAPI + SQLite · React/Vite/TS + Tailwind + shadcn/ui + Monaco.
- Code runs server-side: one short-lived, locked-down Docker container per run (`app/sandbox/`), with the workspace persisted on the host (`data/workspaces/<user>/<exercise>`). `check` mode mounts the hidden tests read-only and parses pytest's JUnit XML report. Run mode joins the internal `academy-sandbox` network (only the gateway is reachable); check mode has no network.
- The learner's Anthropic key is stored encrypted on the server. The sandbox calls the LLM through the platform proxy (`ANTHROPIC_BASE_URL`), which injects the key and records traces and cost.
- Content: Markdown in `content/`. Exercises have `starter/`, `solution/`, `tests/` and recorded LLM fixtures.
- Running project: a Research Assistant built up across modules. LangGraph from Module 6.
- Default model: Haiku 5.5; Sonnet 5.5 for planning and multi-agent.
- Runs get `AGENT_MODEL` (the profile's model) next to `ANTHROPIC_BASE_URL`/`ANTHROPIC_API_KEY`; checks get none of them.
- Search: corpus mounted read-only at `/corpus`; Tavily via the platform proxy (`TAVILY_BASE_URL` + run token) when the profile has a key, corpus fallback otherwise, always announced to the learner (run-output notice + exercise page hint).
- LLM exercise fixtures are hand-written in the exact API format, not recorded (owner's choice: free, repeatable).

## Docs
- [docs/sandbox.md](docs/sandbox.md): how the sandbox works (diagrams)
- [docs/llm-proxy.md](docs/llm-proxy.md): how the LLM proxy, run tokens and traces work (diagrams), and the Tavily routes

## Layout
`backend/` · `frontend/` · `sandbox-image/` · `content/` · `docs/`

API contract = FastAPI-generated OpenAPI (from Pydantic models). No hand-written spec, no frontend mocks. The draft spec from commit 04052a8 (`docs/api/openapi.yaml`) can serve as a reference.

Profile decisions: models come from a fixed catalog (`GET /models`, `app/catalog.py`); the budget is monthly (`monthlyBudgetUsd`, a soft warning); `displayName` is kept. The API uses camelCase on the wire and snake_case in Python (`ApiModel`).

## Commands
- Backend (`backend/`): `uv run pytest`, `uv run ruff check .`, `uv run ruff format --check .`, `uv run mypy app tests`
- Content check (real containers): `uv run python -m app.content_check [--content-dir DIR]`. Every exercise's tests must fail on `starter/` and pass on `solution/` (project steps are layered on the previous step's solution). Run it after every content change.
- Sandbox image: `docker build -t platform-sandbox:dev sandbox-image`. Libraries are pinned in `sandbox-image/requirements.txt` via `uv pip compile`.
- Frontend (`frontend/`): `corepack pnpm dev | build | lint | test` (pnpm is not installed globally; use corepack)
- API types: `corepack pnpm gen:api` exports the FastAPI contract to `frontend/openapi.json` and generates `src/api/schema.d.ts`. Run it after any backend schema change. Both files are committed.

## Gotchas
- Quiz options are shuffled server-side per learner and question (`shuffled_options`, stable across visits), so authoring order doesn't matter. Never write options that refer to their position ("all of the above").
- Starter convention (owner's choice): each stub has a `# TODO:` describing the task, then `raise NotImplementedError`. Exception: "rewrite" exercises (e.g. m2-tool-design) start from working but badly designed code, with `# TODO:` comments saying what to change. Another exception: code that runs at import time (e.g. a decorator body) returns a placeholder with a comment explaining why, because raising there stops pytest from collecting the tests (one collection error instead of per-test feedback).
- Components that copy query data into local state at mount (Quiz, the exercise Workspace) see whatever is cached at that moment. Either keep the cache current (`setQueryData` on mutation success, as in `useAnswerQuiz`; `removeQueries` after bulk changes, as in `useResetProgress`) or wait for this visit's fetch (`isFetchedAfterMount`, as in `ExercisePage`).
- Monaco must stay uncontrolled: `defaultValue` plus `onChange`. Passing `value` back on each keystroke makes the cursor jump to the end. Models are per path, so paths carry a per-visit prefix, and that visit's models are disposed on leave.
- `saveFiles` calls are serialised, and `useFiles` waits for them, so a quick leave-and-return never reads files older than the last save.
- `docker run -v` silently **creates** a missing host folder (it once made empty `tests/` folders inside content). `DockerSandbox` now refuses missing mount sources, and a Check on an exercise without tests fails fast (`hasTests`; the UI hides Check).
- Effects must use braces when calling a function: `useEffect(() => { el.scrollIntoView() })`. Chrome's scroll methods return a Promise; returned from an effect, React later calls it as the cleanup ("destroy is not a function").
- Every route has `errorElement: <RouteError />` (`src/components/RouteError.tsx`).
- Monaco 0.57 creates its own web workers; don't set `MonacoEnvironment.getWorker`. Its package `exports` map `monaco-editor/<x>` to `esm/vs/<x>.js`. It's bundled locally (`src/editor/monaco.ts` plus `loader.config`) and lazy-loaded with the `/exercises/:id` route.
- The exercise page keeps the editor state in `Workspace`, keyed by the files query's `dataUpdatedAt`, so Reset remounts it from fresh files (no setState in effects).
- `EventSource` must be closed on the `done` event; otherwise it reconnects and the server replays the whole run. On `open`, the run state resets, because the server replays from the start.
- The Vite proxy target can be overridden with `API_TARGET=http://127.0.0.1:<port>`, e.g. for isolated smoke tests next to running dev servers.
- After a mutation whose response is the new state (e.g. `PATCH /profile`), write it into the query cache with `setQueryData` before navigating. Invalidation alone leaves stale data for one render, which caused the "onboarding twice" bug. Fake APIs in tests should answer with a small delay, or they hide this class of bug.
- Developer tools: `/api/debug/reset-profile` and `/api/debug/reset-progress` (scope all, module or lesson), gated by `DEBUG_TOOLS` (default **true**, so **turn it off before any shared or cloud deploy**). The UI card on the profile page renders only in `pnpm dev` (`import.meta.env.DEV`). Resetting progress also deletes those runs' LLM traces, so the month-spend estimate drops too.
- Frontend stack: React 19, react-router **v8** (v7-style API: `createBrowserRouter`), TanStack Query, `openapi-fetch`, Tailwind v4 with hand-written shadcn-style components in `src/components/ui`. The theme tokens are CSS variables in `src/index.css` (`.dark` class).
- The Vite proxy targets `127.0.0.1:8000`, not `localhost`: Node may resolve `localhost` to `::1` while uvicorn binds IPv4 only.
- The LLM proxy is a second uvicorn server started in the main app's lifespan (`app/main.py`), with signal capture disabled. Unit tests set `LLM_PROXY_ENABLED=false`; `tests/test_e2e_llm.py` uses port 18001 and its own gateway.
- Podman: `host.containers.internal` reaches the Mac's 127.0.0.1 from the default bridge only, never from the `--internal` network. Docker Desktop: set `SANDBOX_HOST_ALIAS=host.docker.internal`.
- The gateway needs a moment to listen after `docker run -d`. `prepare()` waits for its log line.
- The gateway and network intentionally outlive the backend, so `--reload` stays fast. Clean up with `uv run python -m app.sandbox.cleanup`. Tests must call `cleanup()` with their own prefixes so they never remove the dev gateway.
- Until Module 0 exists, try things with `CONTENT_DIR=tests/fixtures/content` (see README "Try it").
- Current Anthropic SDKs send the key as `Authorization: Bearer`; older ones send `x-api-key`. The proxy accepts both and forwards `x-api-key`.
- In tests, a fake streamed httpx response needs an async iterator as `content`; a `bytes` body is pre-read and `aiter_raw()` fails.
- Schema changes need a migration: change `app/models.py`, then run `uv run alembic revision --autogenerate -m "what changed"` in `backend/` and review the generated file. Startup runs `alembic upgrade head` (`app/db.py: migrate`). `tests/test_migrations.py` fails if models and migrations drift. SQLite batch mode is on (`render_as_batch`).
- `tests/fixtures/` is excluded from pytest collection and mypy (fixture exercises contain their own hidden tests).
- `tests/test_docker_sandbox.py` is skipped unless Docker is running and the sandbox image is built. The local engine is Podman (5.8.5); the `docker` CLI talks to it through `/var/run/docker.sock`.
- Endpoints that start background tasks must be `async def`, so they run on the event loop.
- Open: the IDE flags 1 high-severity vulnerability in the `python:3.12-slim` base image; pin a patched digest.
- TypeScript is pinned to 6.x because typescript-eslint doesn't support TS 7 yet.
- The sandbox's `anthropic` 2.4.0 is built on `httpx2`: a fake client needs `anthropic.Anthropic(http_client=httpx2.Client(transport=httpx2.MockTransport(...)))`; an `httpx.Client` is rejected.
- Starlette shows a deprecation warning recommending `httpx2` for TestClient. The owner decided to stay on `httpx` for now.
