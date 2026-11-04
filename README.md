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
cp .env.example .env
cd backend && uv sync && uv run uvicorn app.main:app --reload   # http://localhost:8000
cd frontend && corepack pnpm install && corepack pnpm dev        # http://localhost:5173
```
