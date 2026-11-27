# CLAUDE.md

Learning platform for AI agent development in Python. The source of truth is [docs/product-brief.md](docs/product-brief.md); read it before making scope decisions.

Area rules live next to the code and load when you work there: [backend/CLAUDE.md](backend/CLAUDE.md), [frontend/CLAUDE.md](frontend/CLAUDE.md), [content/CLAUDE.md](content/CLAUDE.md) (lesson and exercise authoring).

## Working agreement
- Be clear and concise. Prefer more short iterations over long text.
- Deliver one small, reviewable step at a time on `main` (no branches). Stop after each step for the owner's review.
- Commit only when asked; push only when asked. Remote: GitHub `secretprojectalice/python-ai` over SSH (`~/.ssh/spa_github`). No CI yet.
- Gate commits on real exit codes: never `pytest ... | tail && git commit` (the pipe hides failures; this once let a failing commit through). zsh has no `PIPESTATUS`.
- Update these files and the brief whenever a decision changes.
- Content and config load at startup. The owner runs `uvicorn --reload`, which ignores `content/`: restart it by touching `backend/app/main.py`, then check that the API serves the change.

## Current status
- [x] Brainstorm and product brief
- [x] Step 1: repo skeleton
- [x] Step 2: backend. Sub-steps: 2a data and profile/keys ✅ · 2b content and lesson/quiz APIs ✅ · 2c-1 sandbox and runs ✅ · 2c-2 exercise workflow ✅ · 2d-1 LLM proxy, tokens, traces, budget ✅ · 2d-2 gateway network, proxy port, end-to-end demo, cleanup ✅
- [x] Step 3: frontend. Sub-steps: 3a shell, onboarding, lesson reader, quiz, dev tools ✅ · 3b exercise page: editor, runs, tests, trace panel ✅
- [x] Step 4: Module 0. Sub-steps: 4a Alembic migrations ✅ · 4b content check command ✅ · 4c Module 0 lesson plan ✅ · 4d Module 0 content: 0.0 + 0.1 ✅ · 0.2 ✅ · 0.3 ✅ · 0.4 ✅ · 0.5 ✅ · 0.6 ✅
- [x] Step 5: Module 1. Sub-steps: 5a lesson plan ✅ (in the brief) · 5b `AGENT_MODEL` in run env ✅ · 5c lesson 1.1 ✅ · 5d lesson 1.2 ✅ · 5e lesson 1.3 ✅ · 5f lesson 1.4 ✅ · 5g project step P1 ✅
- [x] Step 6: Module 2. Sub-steps: 6a corpus ✅ · 6b-1 Tavily through the proxy (backend) ✅ · 6b-2 no-key hint on the exercise page ✅ · 6c lesson 2.1 ✅ · 6d lesson 2.2 ✅ · 6e lesson 2.3 ✅ · 6f lesson 2.4 ✅ · 6g lesson 2.5 ✅ · 6h project step P2 ✅
- [x] Step 7: Module 3. Sub-steps: 7a lesson plan ✅ (in the brief) · 7b lesson 3.1 ✅ · 7c lesson 3.2 ✅ · 7d lesson 3.3 ✅ · 7e lesson 3.4 ✅ · 7f project step P3 (lesson 3.5) ✅
- [x] Step 8: Module 4. Sub-steps: 8a lesson plan ✅ (in the brief) · 8b lesson 4.1 ✅ · 8c lesson 4.2 ✅ · 8d project step P4 (lesson 4.3) ✅
- [x] Step 9: Module 5. Sub-steps: 9a lesson plan ✅ (in the brief) · 9b lesson 5.1 ✅ · 9c embedding model in the sandbox image ✅ · 9d lesson 5.2 ✅ · 9e lesson 5.3 ✅ · 9f lesson 5.4 ✅ · 9g project step P5 (lesson 5.5) ✅
- [ ] Step 10: Module 6. Sub-steps: 10a lesson plan ✅ (in the brief) · 10b LangGraph in the sandbox image ✅ · 10c lesson 6.1 ✅ · 10d lesson 6.2 ✅ · 10e lesson 6.3 · 10f lesson 6.4 · 10g project step P6 (lesson 6.5)
- Parked on branch `tests/check-text-retrofit` (not merged, owner's choice): `check_text` in 7 earlier exercises' tests, plus a `hint` argument and a clear message for non-str output. Merge it when learners find test failures hard to read; re-run the content check after merging.

## Key decisions (summary)
- MVP: self-study, single implicit user (`users.role` reserved for mentor mode later).
- Onboarding: name, model and budget, then the Anthropic key. Tavily is configured on the profile page only.
- Stack: FastAPI + SQLite · React/Vite/TS + Tailwind + shadcn/ui + Monaco.
- Code runs server-side: one short-lived, locked-down Docker container per run (`app/sandbox/`), with the workspace persisted on the host (`data/workspaces/<user>/<exercise>`). `check` mode mounts the hidden tests read-only and parses pytest's JUnit XML report. Run mode joins the internal `academy-sandbox` network (only the gateway is reachable); check mode has no network.
- The learner's Anthropic key is stored encrypted on the server. The sandbox calls the LLM through the platform proxy (`ANTHROPIC_BASE_URL`), which injects the key and records traces and cost.
- Content: Markdown in `content/`. Exercises have `starter/`, `solution/`, `tests/` and hand-written LLM fixtures (exact API format, not recorded: free and repeatable).
- Running project: a Research Assistant built up across modules, by hand in v1 to v5. Module 6 restarts it clean on LangGraph (v6, about 4 files; not a port of v5); only `search_corpus` and API citations carry over, as given code.
- Default model: Haiku 5.5; Sonnet 5.5 for planning and multi-agent.
- Runs get `AGENT_MODEL` (the profile's model) next to `ANTHROPIC_BASE_URL`/`ANTHROPIC_API_KEY`; checks get none of them.
- LangGraph (Module 6+): `langgraph` in the sandbox image; nodes call the raw Anthropic SDK (no `langchain-anthropic`), so the proxy, citations and replay tests work unchanged.
- Embeddings (Module 5): Anthropic has none; a local model (`fastembed` + `BAAI/bge-small-en-v1.5`) is baked into the sandbox image, so no key and no network. Hosted APIs (Voyage) are shown in lessons only. Hidden tests use a fake embedder.
- Search: corpus mounted read-only at `/corpus`; Tavily via the platform proxy (`TAVILY_BASE_URL` + run token) when the profile has a key, corpus fallback otherwise, always announced to the learner (run-output notice + exercise page hint).
- API contract = FastAPI-generated OpenAPI (from Pydantic models). No hand-written spec, no frontend mocks. The draft spec from commit 04052a8 (`docs/api/openapi.yaml`) can serve as a reference.
- Profile: models come from a fixed catalog (`GET /models`, `app/catalog.py`); the budget is monthly (`monthlyBudgetUsd`, a soft warning); `displayName` is kept. The API uses camelCase on the wire and snake_case in Python (`ApiModel`).

## Docs
- [docs/backlog.md](docs/backlog.md): improvements for later (add to it; remove what is done)
- [docs/sandbox.md](docs/sandbox.md): how the sandbox works (diagrams)
- [docs/llm-proxy.md](docs/llm-proxy.md): how the LLM proxy, run tokens and traces work (diagrams), and the Tavily routes
- [content/README.md](content/README.md): content file formats

## Layout
`backend/` · `frontend/` · `sandbox-image/` · `content/` · `docs/`

## Commands
- Backend (`backend/`): `uv run pytest`, `uv run ruff check .`, `uv run ruff format --check .`, `uv run mypy app tests`
- Content check (real containers, in `backend/`): `uv run python -m app.content_check [--content-dir DIR]`. Run it after every content change.
- Sandbox image: `docker build -t platform-sandbox:dev sandbox-image`. Libraries are pinned in `sandbox-image/requirements.txt` via `uv pip compile`.
- Frontend (`frontend/`): `corepack pnpm dev | build | lint | test` (pnpm is not installed globally; use corepack)
- API types: `corepack pnpm gen:api` exports the FastAPI contract to `frontend/openapi.json` and generates `src/api/schema.d.ts`. Run it after any backend schema change. Both files are committed.

## Across areas
- Container engine: Podman (5.8.5); the `docker` CLI talks to it through `/var/run/docker.sock`.
- Developer tools (`/api/debug/reset-profile`, `/api/debug/reset-progress`) are gated by `DEBUG_TOOLS`, default **true**: **turn it off before any shared or cloud deploy**.
- Open: the IDE flags 1 high-severity vulnerability in the `python:3.12-slim` base image; pin a patched digest.
