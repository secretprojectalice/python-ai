# Product Brief — AI Agents in Python Learning Platform

_Last updated: 2026-11-06_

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
| 6 | Planning & reflection (LangGraph introduced): workflows vs agents and the workflow patterns (chain, route, parallelize; routing by task, including cheap vs capable model), human-in-the-loop (pause and resume with `interrupt` + checkpoints, approving a plan, clarifying questions, escalation), reflection as evaluator-optimizer; the Research Assistant restarts clean on LangGraph (v6): not a port of the v5 class | Plan → approve → execute → critique |
| 7 | Agent Skills | Packaged capabilities |
| 8 | MCP — fundamentals, advanced, auth | Own MCP server for the assistant |
| 9 | Multi-agent orchestration (LangGraph): hub-and-spoke (a supervisor delegates to specialists and combines results) as the main pattern, compared with peer handoffs and hierarchies | Supervisor plus searcher, reader and writer agents |
| 10 | Evals, observability, guardrails | Eval suite + prompt-injection defenses |

- Framework approach: from scratch with the raw Anthropic SDK first, LangGraph from M6.
- Short Python tips appear inline wherever needed.
- No separate capstone: the Research Assistant is built up across the whole course.
- **Clean restart at Module 6 (owner's decision, 2026-11-27):** v1 to v5 are built by hand to learn how agents work; by v5 the project is ~15 files and a large class. v6 starts fresh on LangGraph with about 4 files (`graph.py` written by the learner; `library.py` with `search_corpus` and `cited_answer` given; prompts; `main.py`). The project-step lesson opens with a table mapping each v5 feature to what replaces it: the loop and `max_turns` -> the graph and its recursion limit; rollback and history -> the checkpointer; approval hooks -> `interrupt`; clearing and compaction -> the API's context editing or compaction (one line, not in the project); caching -> automatic caching (one line); budget -> a counter in the state or dropped; memory files -> dropped (the LangGraph store if it returns later). Kept: `search_corpus` and API citations.

### Lesson plans
Each lesson: ~15 min reading with a "Why this matters for agents" box, 3–5 quiz questions, 1 exercise.

**Module 0 (optional):** 0.0 Diagnostic (10 questions; 8+ correct suggests skipping to M1) · 0.1 Type hints and Pydantic · 0.2 Decorators · 0.3 async/await · 0.4 Generators and streaming · 0.5 HTTP, JSON and retries · 0.6 Config, secrets and tests.

**Module 1:**
| # | Lesson | Exercise |
|---|---|---|
| 1.1 | Your first call: Messages API, response anatomy (content blocks, `stop_reason`, `usage`), tokens and cost | `ask(client, question)`: text and usage; Run makes a real call |
| 1.2 | Conversations and system prompts: the API is stateless, roles, system prompt | `Chat` class keeping history |
| 1.3 | Controlling output: `max_tokens`, temperature, stop sequences, structured JSON validated with Pydantic | Extract a typed record, one retry on invalid JSON |
| 1.4 | The agent loop: `tool_use` → `tool_result` → until `end_turn`, turn cap | `run_agent(client, task, tools)` with a calculator tool |
| P1 | Research Assistant v1 | CLI assistant: system prompt, conversation, loop, turn and token budget, usage/cost summary |

**Module 2:**
| # | Lesson | Exercise |
|---|---|---|
| 2.1 | Designing good tools: names, descriptions, input schemas, granularity, compact results, errors that tell the model what to do next | Rewrite 3 badly designed tools (specs and error messages tested) |
| 2.2 | Tools from code, validated: schemas from type hints/Pydantic, validate before running, send validation errors back; `strict: true` | `@tool` decorator that builds the spec and validates input |
| 2.3 | Parallel tool calls in an agent (builds on 0.3, no repeats): which calls may overlap (reads together, writes alone, in the model's order), a `read_only` flag with "write" as the safe default, timeouts for reads only, `disable_parallel_tool_use`, `AsyncAnthropic`, start/check jobs for minute-long work | `plan_batches` + `run_turn` in an async agent loop |
| 2.4 | Search, then read: snippets with ids, a separate paginated reader, trimming large results; real web search with Tavily | `search` + `read_document` over the corpus; a Tavily search tool |
| 2.5 | Hooks around tool calls: before (allow, block, approve, fix input) and after (trim, redact, log); the Agent SDK's `PreToolUse`/`PostToolUse` | `before_tool`/`after_tool` hooks in the loop |
| P2 | Research Assistant v2 (lesson 2.6, builds on the learner's own v1) | Search + read tools (Tavily when a key is set, the corpus otherwise), every call through hooks, a result-trimming hook, citations as `[id]` checked in code: cited and read = source, cited but never read = unverified (reads roll back with a failed question) |

Platform work first: **6a** a shared corpus (~25 original short articles on agent topics in `content/corpus/`, mounted read-only at `/corpus` in runs and checks; reused in M5). **6b** Tavily through the platform proxy: runs get `TAVILY_BASE_URL` and a run token as `TAVILY_API_KEY`; the proxy injects the learner's real key and records the call in the trace. Without a Tavily key these variables are absent and code falls back to the corpus, and the learner is told so explicitly: the platform prints a notice at the start of the run output ("No Tavily key on your profile: searching the bundled corpus. Add one on the Profile page.") for exercises that declare they use search, the exercise page shows the same hint, and the learner's own fallback code must say which source it used. Hidden tests fake Tavily with `httpx.MockTransport`.

**Module 3** (one session's context: small and cheap; Module 4 covers what lasts across sessions, Module 5 retrieval). Already covered, not repeated: tokens and cost (1.1), history growth and dropping old turns (1.2), visible truncation (2.1), paging (2.4), the trimming hook (2.6).
| # | Lesson | Exercise |
|---|---|---|
| 3.1 | What fills the window: system prompt, tool specs, history, tool results; counting tokens before a call with `count_tokens`; what happens at the limit | `context_report(...)`: tokens per part (system, tools, messages) and the share of the window used |
| 3.2 | Prompt caching: prefix order (tools, system, messages), `cache_control` breakpoints, the minimum cacheable size (512 tokens on Haiku 5.5), what silently breaks the cache, `cache_read`/`cache_creation` usage | Cache breakpoints in an agent loop; a cost function that counts cached tokens |
| 3.3 | Clearing old tool results: a short placeholder instead of the stale result, `tool_use`/`tool_result` pairs kept valid; the model notes what it learned before results go; clearing breaks the cache, so clear in batches above a threshold; the API's context editing (`clear_tool_uses_20250919`, beta, Haiku/Sonnet/Opus 5.5) does it server-side | `clear_old_results(messages, keep_last)` and a threshold check in the loop |
| 3.4 | Compaction: above a token threshold, summarize the head and keep the newest turns word for word; cut at an assistant message so no call loses its result; the summary call reuses system, tools and head (cache) with `tool_choice: none`; what a summary must keep; the API's compaction (beta, Haiku/Sonnet/Opus 5.5: on demand, or at a threshold of at least 50,000 tokens) shown, learners write their own | `find_cut`, `compact` with the summary call replayed from a fixture, and a threshold check in the loop |
| P3 | Research Assistant v3 (lesson 3.5, builds on the learner's own v2) | Given: caching, clearing (copy-in snippets) and `context.py` (call_cost, clear_old_results, summarize). The learner writes where they meet the assistant: a budget that counts cached tokens (and summary calls), rollback with a snapshot that survives clearing, and compaction between questions (before the snapshot, so a failed question keeps it) |

The platform proxy already forwards `count_tokens` and beta headers, and its cost tracking already counts cached tokens.

**Module 4** (what lasts across sessions; Module 3 covered one session, Module 5 covers retrieval with embeddings, so no embeddings here). Already covered, not repeated: history as short-term memory (1.2), the session `Notebook` (v1), compaction (3.4), hooks (2.5). Provider-neutral: Claude's own memory tool (`memory_20250818`, client-side file commands under `/memories`) is mentioned in 4.1 as the ready-made version of the same idea, not taught as its own lesson.
| # | Lesson | Exercise |
|---|---|---|
| 4.1 | Long-term memory: always outside the model; kinds (facts and preferences, episodes, procedures); memory as files the agent edits through its own tools; path safety for any tool that takes a path from the model; when to load memory (all of it at session start, in the first message so the cache holds, vs on demand through a tool) | A file-based memory store behind small tools (list, read, write, delete) with path checks the tests enforce (`../`, absolute paths, encoded `%2e%2e`); the session starts with the memory index in the first message |
| 4.2 | Keeping memory correct and safe: update instead of append (operations add/update/delete, as in Mem0 and LangMem); what not to store; dates and expiry; memory poisoning (a web page plants an instruction that is obeyed in every later session); the model proposes, code decides: rules enforced in code (no secrets, no instruction-like text, approval for anything that came from a tool result, each memory's source recorded); recalled memory is data, not instructions | Given: the extraction call (structured output, 1.3). The learner writes `check_op` (block, ask, allow) and `apply_ops` (approval, source and date on every file, one failure doesn't stop the rest) |
| P4 | Research Assistant v4 (lesson 4.3, builds on the learner's own v3) | Starts from memory wired the simple way; Run triggers two bugs and prints BUG (a failed question leaves a memory file behind; the first message after compaction loses the memory index). The learner fixes both: the index in every first message, and memory writes queued during a question and applied through 4.2's rules only when it succeeds. Run then prints OK; run twice and the second session knows the first |

**Module 5** (retrieval over the bundled corpus; Module 2 searched by counting keyword matches, Module 4 kept memory as files without embeddings). Already covered, not repeated: keyword search over the corpus (2.4), citations as `[id]` checked in code (2.6), structured outputs (1.3), context limits (Module 3). Anthropic has no embeddings model: embeddings come from a small local model baked into the sandbox image (no key, works offline); hosted embedding APIs (Voyage AI, which Anthropic's docs point to) are mentioned as the production option. Hidden tests use a fake embedder.
| # | Lesson | Exercise |
|---|---|---|
| 5.1 | Chunking: why whole documents retrieve badly; splitting at headings and paragraphs, chunk size, overlap; each chunk keeps its document id, title and heading | `chunk_document(doc)` into chunks with ids like `prompt-caching#2` |
| 5.2 | Embeddings and vector search: what a vector means, cosine similarity, query vs document embeddings, an in-memory index (no vector database at this size), where semantic search beats keywords and where it loses (exact names and ids); MMR (Maximal Marginal Relevance) so overlapping chunks of one document don't fill the top-k (one chunk per document as the simple alternative) | `VectorIndex` with `add` (one batched passage call) and `search(query, k)`, the embed function passed in; a `search_corpus` tool over it. MMR is a lesson section plus a Run demo with a given `mmr`, not a task: measured on this corpus, it barely helps (sections are distinct) and pushes out right answers at `lam = 0.5` |
| 5.3 | Better retrieval, measured: a labelled eval set and the hit rate at k; BM25 (given); hybrid keyword + vector with reciprocal rank fusion; reranking a wide candidate set (cross-encoders, an LLM as judge); contextual retrieval (Anthropic's numbers, theory only: 129 calls per Run) | `hit_rate(eval_set, search, k)`, `fuse(rankings, k=60)`, `rerank(...)` with a replayed structured-output call that cleans up a sloppy answer and falls back to the original order. Run: five searches on 14 labelled questions; on this small corpus hybrid changes which question fails rather than how many, and the lesson says so |
| 5.4 | Grounded answers: results as `search_result` blocks with API citations, reading the citations from the response, saying "not found" when retrieval finds nothing; citations can't be combined with structured outputs | `to_search_results` (one text block per paragraph, citations on, `No passages found.` when empty) and `cited_answer` (numbered passages, a `grounded` flag); the tool loop is given |
| P5 | Research Assistant v5 (lesson 5.5, builds on the learner's own v4) | `search_corpus_tool(index)`: BM25 + vector rankings fused, top 3 as `search_result` blocks (replaces v4's search + read_document; web search is off in v5); API citations replace v2's `[id]` check (an explicit swap: `CITATION_RULE`, `check_citations`, `read_ids`, `Reply.unverified` go; `GROUNDED_RULE`, `cited_answer`, `Reply.grounded` come); a Run compares v4's and v5's top 3 for the same questions |

Platform work before 5.2 ✅: `fastembed` with `BAAI/bge-small-en-v1.5` (384-number vectors) in the sandbox image, the model baked in at build time since runs reach only the gateway and checks have no network. The image grew from 173 MB to 508 MB; container start time is unchanged.

**Module 6** (LangGraph introduced; the Research Assistant restarts clean, see the decision above). Already covered, not repeated: the hand-written agent loop (1.4), approval as a before-hook decision (2.5), structured output (1.3). LangGraph runs the graph (state, edges, checkpoints, pauses); nodes call the raw Anthropic SDK (`client.messages.create`), no `langchain-anthropic`, so citations, `search_result` blocks, the proxy and replay tests work as before. Exercises go back to the spec + hints format (no Step by step: owner's choice for the fresh start).
| # | Lesson | Exercise |
|---|---|---|
| 6.1 | Workflows vs agents (code decides the steps vs the model does); LangGraph basics: state, nodes, edges; the chain pattern with a gate between steps | A 3-node chain: outline -> check the outline (a gate in plain code) -> write |
| 6.2 | Routing and parallel steps: conditional edges; routing by task, including a cheap model for easy questions and a capable one for hard ones; fan-out with `Send` and a reducer that merges results | A router that sends a question to Haiku or Sonnet; split a question into parts, search them in parallel, merge |
| 6.3 | Human in the loop: checkpointer and `thread_id`; `interrupt()` pauses, `Command(resume=...)` continues; approve, edit or reject a plan; clarifying questions; escalation. Compared with 2.5: a hook asks within one call, an interrupt can wait hours. Persistent checkpointers (SQLite, Postgres) in the lesson only | plan -> interrupt for approval -> execute, resumed with approve, edit or reject |
| 6.4 | Reflection (evaluator-optimizer): writer and critic in a loop; the critic answers with structured output (pass or revise, plus feedback); a round limit; when reflection pays off and when it only costs | draft -> critique -> revise, stopping on pass or after 2 rounds |
| P6 | Research Assistant v6 (lesson 6.5, a clean restart, not built on v5) | plan (Sonnet) -> approve (interrupt) -> research (a node running the search loop with citations) -> critique -> revise or finish. The learner writes `graph.py` (state, nodes, edges); given: `library.py` (`search_corpus`, `cited_answer`, the research loop), `prompts.py`, `main.py`. The lesson opens with the v5 -> v6 table |

Platform work before 6.1 ✅: `langgraph` 1.2.24 in the sandbox image (+50 MB, 508 MB to 558 MB; import about 2 s under 1 CPU). Checked in a locked-down container: a chain with a conditional edge, fan-out with `Send` and an `operator.add` reducer, `interrupt` + `Command(resume=...)` with `InMemorySaver` and `thread_id`, and `GraphRecursionError` from `recursion_limit`. Runs have no keyboard input: the "human" is a scripted function in `main.py`.

Exercise code receives the `client` as a parameter. Hidden tests give it a real `Anthropic` client whose HTTP transport replays **hand-written** responses in the exact API format (validated against the SDK's `Message` type) and records the requests sent. Runs read the model from `AGENT_MODEL`, injected from the learner's profile.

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
Browser (React SPA) ──HTTP/SSE─▶ FastAPI ──▶ Sandbox interface ──▶ short-lived Docker container per run
                                    │                                   │ (workspace persisted on host, mounted)
                                    │                                   ▼
                                    └──── LLM proxy ◀── ANTHROPIC_BASE_URL + session token
                                              │ injects real key, records traces/cost, enforces budget
                                              ▼
                                         Anthropic API
```
- The learner's key never reaches the browser or the sandbox.
- `Sandbox` interface (`run(spec)` → streamed output events): local Docker now (one locked-down `docker run --rm` per run); hosted (e.g. E2B) can be swapped in when moving to the cloud. A warm container pool can be added behind the same interface if start latency is too high.
- Search: a bundled corpus (`/corpus`) by default; real Tavily search through the platform proxy when the learner adds a Tavily key (BYOK; free tier 1,000 credits/month, basic search = 1 credit).

## 7. Tech Stack
| Layer | Choice |
|---|---|
| Backend | Python, FastAPI, SQLite (→ Postgres later), uv, ruff, mypy, pytest |
| Frontend | React + Vite + TypeScript, Tailwind, shadcn/ui, Monaco, pnpm, eslint, vitest |
| API contract | Generated by FastAPI from Pydantic models; frontend TS types generated from it |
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
- **Performance:** run start < 2 s warm / < 10 s cold; streamed output; default 120 s timeout (per-exercise override); 1–3 concurrent users.
- **Security:** non-root, unprivileged containers; 1 CPU / 1 GB RAM / disk quota; outbound network only via proxy + allowlist; keys encrypted at rest (master key in `.env`); no secrets in logs/traces; no external telemetry.
- **Compatibility:** latest desktop Chrome & Firefox; English only; light/dark theme; basic a11y (semantic HTML, contrast).
- **Maintainability:** pinned dependencies in the sandbox image; config via env vars; nothing local-only baked in.

## 10. Out of Scope (MVP)
Mobile responsiveness · facilitated mode (mentor/mentee) · authentication (single implicit user) · cloud hosting · hosted sandbox · in-browser terminal · CI · i18n.

## 11. Delivery Plan
Small steps, each reviewed by the product owner on `main` before the next one starts:
1. Repo skeleton (layout, tooling) ✅
2. Backend: initial sandbox, APIs, LLM proxy (API reviewed via Pydantic models + `/docs`)
3. Frontend: onboarding, lesson reader, editor, quiz, trace panel — against the real API
4. Module 0 content
5. Module 1 content
6. Module 2: corpus, Tavily proxy, lessons 2.1–2.5, P2 ✅
7. Module 3: lessons 3.1–3.4, P3 (lesson 3.5) ✅
8. Module 4: lessons 4.1–4.2, P4 (lesson 4.3) ✅
9. Module 5: lessons 5.1–5.4, P5 (lesson 5.5)

Modules 6–10 follow iteratively after the owner's feedback.
