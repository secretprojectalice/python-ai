# Product Brief — AI Agents in Python Learning Platform

_Last updated: 2026-11-04_

## 1. Vision
A web portal that teaches AI agent development in Python through a mixed, highly hands-on format: short readings → quizzes → in-browser coding → seeing your agent actually run (with traces).

## 2. Audience
People with basic Python and basic Generative AI knowledge.

## 3. Modes
| Mode | Status |
|---|---|
| Self-study | **MVP** |
| Facilitated (mentee + mentor roles) | Post-MVP (data model ready: `users.role`) |

First MVP user: the product owner, studying the course while it is built.

## 4. Curriculum
Module → lessons (15–30 min) → each lesson: reading, 3–5 question quiz, 1–2 coding tasks. Each module ends with a **running-project step**.

| # | Module | Running-project step (Research Assistant) |
|---|---|---|
| 0 | Python for agents (optional, diagnostic quiz to skip): type hints, Pydantic, async/await, decorators, generators/streaming, httpx/JSON, config & secrets, retries/errors, uv, pytest | — |
| 1 | LLM API & the agent loop | Raw agent loop with Claude |
| 2 | Tool use / function calling | Search + document tools |
| 3 | Context engineering | Context window management |
| 4 | Memory | Short- and long-term memory |
| 5 | RAG | Retrieval over bundled corpus, citations |
| 6 | Planning & reflection (LangGraph introduced) | Plan → execute → critique |
| 7 | Agent Skills | Packaged capabilities |
| 8 | MCP — fundamentals, advanced, auth | Own MCP server for the assistant |
| 9 | Multi-agent orchestration (LangGraph) | Split into collaborating agents |
| 10 | Evals, observability, guardrails | Eval suite + prompt-injection defenses |

- Framework approach: from scratch with the raw Anthropic SDK first, LangGraph from M6.
- Short Python tips appear inline wherever needed.
- No separate capstone: the Research Assistant is built up across the whole course.

## 5. Key Features (MVP)
- **Onboarding/profile:** enter Anthropic API key (validated, stored encrypted), optional Tavily key, model preference.
- **Lesson reader:** Markdown content.
- **Quizzes:** single choice, multi choice, predict-the-output / spot-the-bug; instant explanations; unlimited retries.
- **Editor:** Monaco, multi-file workspace (file tree), Run, streamed output. No terminal.
- **Trace panel:** timeline of LLM calls, tool calls, tokens, cost per run.
- **Exercise checking:** hidden pytest tests against recorded LLM responses (pass/fail) + live run for real results; LLM-as-judge only for open-ended tasks (prompt/eval design).
- **Hints → solution:** progressive hints; solution revealed after pass, N failed attempts, or "give up" (recorded).
- **Progression:** free navigation with a suggested order; a running-project step can start from the previous step's reference checkpoint.
- **Progress:** lessons completed, quiz scores, attempts, pass/fail, hints/reveals, approx. time; "resume" button; per-module dashboard.

## 6. Architecture
```
Browser (React SPA) ──HTTP/WS──▶ FastAPI ──▶ Sandbox interface ──▶ Docker container per learner
                                    │                                   │ (persistent workspace)
                                    │                                   ▼
                                    └──── LLM proxy ◀── ANTHROPIC_BASE_URL + session token
                                              │ injects real key, records traces/cost, enforces budget
                                              ▼
                                         Anthropic API
```
- The learner's key never reaches the browser or the sandbox.
- `Sandbox` interface (`run`, `read_file`, `write_file`): local Docker now; hosted (e.g. E2B) can be swapped in when moving to the cloud.
- Search: bundled corpus + mock search by default; real Tavily search is optional (BYOK).

## 7. Tech Stack
| Layer | Choice |
|---|---|
| Backend | Python, FastAPI, SQLite (→ Postgres later), uv, ruff, mypy, pytest |
| Frontend | React + Vite + TypeScript, Tailwind, shadcn/ui, Monaco, pnpm, eslint, vitest |
| API contract | OpenAPI defined first; frontend develops against mocks |
| Sandbox | Docker image with pinned library versions |
| LLM | Anthropic; default Haiku 5.5, Sonnet 5.5 for planning/multi-agent; user can override |
| Runtime | Local `docker compose up` |
| VCS | Local git, `main` branch only, no CI yet |

## 8. Content Authoring
- Markdown + frontmatter in `content/`.
- Exercise = folder with `starter/`, `solution/`, `tests/`, recorded LLM fixtures.
- Content check: solution must pass the tests, starter must fail them.
- Claude drafts content; the product owner reviews it.

## 9. Non-Functional Requirements
- **Performance:** run start < 2 s warm / < 10 s cold; streamed output; default 120 s timeout (per-exercise override); idle container stopped after 30 min, workspace kept; 1–3 concurrent users.
- **Security:** non-root, unprivileged containers; 1 CPU / 1 GB RAM / disk quota; outbound network only via proxy + allowlist; keys encrypted at rest (master key in `.env`); no secrets in logs/traces; no external telemetry.
- **Compatibility:** latest desktop Chrome & Firefox; English only; light/dark theme; basic a11y (semantic HTML, contrast).
- **Maintainability:** pinned dependencies in the sandbox image; config via env vars; nothing local-only baked in.

## 10. Out of Scope (MVP)
Mobile responsiveness · facilitated mode (mentor/mentee) · authentication (single implicit user) · cloud hosting · hosted sandbox · in-browser terminal · CI · i18n.

## 11. Delivery Plan
Small steps, each reviewed by the product owner on `main` before the next one starts:
1. Repo skeleton (layout, tooling, OpenAPI contract)
2. Frontend: onboarding, lesson reader, editor, quiz (mock), trace panel — against mocks
3. Backend: initial sandbox, APIs, LLM proxy
4. Module 0 content
5. Module 1 content

Modules 2–10 follow iteratively after the owner's feedback.
