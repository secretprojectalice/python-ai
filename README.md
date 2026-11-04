# AI Agents in Python — Learning Platform

Hands-on learning portal for AI agent development in Python. See [docs/product-brief.md](docs/product-brief.md).

## Layout
| Dir | Purpose |
|---|---|
| `backend/` | FastAPI app (API, sandbox orchestration, LLM proxy) |
| `frontend/` | React + Vite + TS SPA |
| `sandbox-image/` | Docker image learners' code runs in |
| `content/` | Modules, lessons, quizzes, exercises |
| `docs/` | Product brief, API contract |

## Dev
```bash
cp .env.example .env                                    # then generate APP_SECRET_KEY (see the file)
docker build -t platform-sandbox:dev sandbox-image      # Docker or Podman; rebuild after sandbox-image/ changes
cd backend && uv sync && uv run uvicorn app.main:app --reload   # API :8000, LLM proxy :8001
cd frontend && corepack pnpm install && corepack pnpm dev        # http://localhost:5173
```

The backend leaves the LLM gateway container and the `academy-sandbox` network running between restarts, so `--reload` stays fast. To remove them (the next start recreates them):
```bash
cd backend && uv run python -m app.sandbox.cleanup
```

## Try it (before Module 0 exists)
Start the backend with the demo course from the test fixtures:
```bash
cd backend && CONTENT_DIR=tests/fixtures/content uv run uvicorn app.main:app --reload
```
Then start the frontend (`cd frontend && corepack pnpm dev`) and open http://localhost:5173: onboarding, then lessons, quizzes and exercises from the demo course. Try **Module 1 → The loop → Say hello to Claude → Run** for a real Haiku call with its trace. Everything also works through the API docs at http://localhost:8000/docs or with curl:
```bash
# 1. Save your Anthropic key (checked with a free call, stored encrypted)
curl -X PUT localhost:8000/api/profile/keys/anthropic -H 'content-type: application/json' -d '{"key":"sk-ant-..."}'
# 2. Look at the demo exercise code
curl localhost:8000/api/exercises/m1-llm-demo/files
# 3. Run it: a real Claude Haiku call from inside the sandbox
RUN=$(curl -s -X POST localhost:8000/api/exercises/m1-llm-demo/runs -H 'content-type: application/json' -d '{"mode":"run"}' | python3 -c 'import json,sys;print(json.load(sys.stdin)["runId"])')
# 4. Watch it live (output, trace span, done), then the stored result with trace and totals
curl -N localhost:8000/api/runs/$RUN/events
curl localhost:8000/api/runs/$RUN
```
