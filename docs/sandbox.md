# How the sandbox works

Learner code never runs inside the backend process. Each **Run** or **Check** starts a fresh, locked-down container. The container is removed when the run ends. The learner's files live on the host and are mounted in.

## 1. Components

```mermaid
flowchart LR
    U([Learner]) --> B["Browser<br/>editor + Run / Check"]

    subgraph HOST["Your machine (host)"]
        direction LR
        subgraph API["FastAPI backend"]
            R["routers/exercises.py<br/>routers/runs.py"]
            M["runs.py<br/>RunManager<br/>(background task + live event log)"]
            S["sandbox/docker.py<br/>DockerSandbox"]
            R --> M --> S
        end
        DB[("SQLite<br/>runs table")]
        WS[/"data/workspaces/&lt;user&gt;/&lt;exercise&gt;<br/>learner files (persistent)"/]
        T[/"content/.../tests<br/>hidden tests"/]
        O[/"data/runs/&lt;run_id&gt;<br/>junit.xml (temp)"/]
        CLI["docker CLI"] --> P["Podman engine"]
    end

    subgraph C["Container (docker run --rm, per run)"]
        direction TB
        PY["python main.py<br/>or pytest /check/tests"]
        L["non-root uid 10001 · 1 CPU · 1 GB<br/>read-only FS · timeout<br/>network: none (check) / gateway only (run)"]
    end

    B -- "1. PUT /files" --> R
    R -- "save" --> WS
    B -- "2. POST /runs" --> R
    S -- "3. spawn" --> CLI
    P -- "4. start" --> C
    WS -. "mount /workspace<br/>(rw run · ro check)" .-> C
    T -. "mount /check/tests (ro, check only)" .-> C
    O -. "mount /out (check only)" .-> C
    C -- "5. stdout / stderr" --> S
    M -- "6. result" --> DB
    M -- "7. SSE /runs/{id}/events" --> B
```

| Piece | Role |
|---|---|
| `routers/exercises.py`, `routers/runs.py` | HTTP API: save files, start a run, stream events |
| `runs.py` → `RunManager` | Runs each run as a background task. Keeps an in-memory event log that any number of listeners can replay, and saves the result to SQLite |
| `sandbox/base.py` → `Sandbox` | Interface: `run(spec)` streams output events and then one `Exit` event. A hosted sandbox can replace Docker here |
| `sandbox/docker.py` → `DockerSandbox` | Builds the `docker run` command (limits, mounts) and streams its output |
| Podman / Docker | Container engine on the host. The `docker` CLI talks to it through `/var/run/docker.sock` |

## 2. One run, step by step

```mermaid
sequenceDiagram
    autonumber
    actor L as Learner
    participant B as Browser
    participant API as FastAPI routers
    participant RM as RunManager
    participant DS as DockerSandbox
    participant P as Podman
    participant C as Container
    participant DB as SQLite

    L->>B: edit code, click Run / Check
    B->>API: PUT /exercises/{id}/files
    API->>API: validate paths, write to data/workspaces/...
    B->>API: POST /exercises/{id}/runs {mode}
    API->>RM: start(...)
    RM->>DB: insert run (queued)
    RM-->>API: run_id (background task started)
    API-->>B: 202 {runId}
    B->>API: GET /runs/{id}/events (SSE, stays open)
    API->>RM: follow live event log

    RM->>DS: run(RunSpec)
    DS->>P: docker run --rm (limits, mounts, network)
    P->>C: start container
    C->>C: python main.py  /  pytest /check/tests
    loop while running
        C-->>DS: stdout / stderr chunk
        DS-->>RM: Output event
        RM-->>B: data: {"type":"stdout",...}
    end
    alt timeout
        DS->>P: docker kill
    end
    C-->>DS: exit code (container removed)
    opt check mode
        RM->>RM: parse /out/junit.xml
        RM-->>B: data: {"type":"test",...} per test
    end
    RM->>DB: update run (status, output, tests)
    RM-->>B: data: {"type":"done","status":...}
```

## 3. Run vs Check

| | **Run** | **Check** |
|---|---|---|
| Command | `python <entrypoint>` | `pytest /check/tests --junitxml=/out/junit.xml` |
| `/workspace` | read-write | read-only, so checks can't change your files |
| Hidden tests | not mounted | mounted read-only at `/check/tests` |
| Result | exit code 0 → `succeeded` | every test passed → `succeeded` |

## 4. Safety limits (every container)
Non-root user (uid 10001) · 1 CPU · 1 GB RAM, no swap · max 256 processes · all Linux capabilities dropped · `no-new-privileges` · read-only root filesystem (only `/tmp` is writable, 64 MB) · **network:** `check` runs have none; `run` runs join the internal `academy-sandbox` network, where the only reachable host is the LLM gateway (see [llm-proxy.md](llm-proxy.md)) · hard kill on timeout.

## 5. What the image contains
`python:3.12-slim` plus the libraries pinned in `sandbox-image/requirements.txt`: `anthropic`, `pydantic`, `httpx`, `pytest`, and `fastembed` with the embedding model `BAAI/bge-small-en-v1.5` (384 numbers per vector) for Module 5. The model is downloaded at build time into `/opt/models` (`FASTEMBED_CACHE_PATH`, with `HF_HUB_OFFLINE=1`), because runs reach only the gateway and checks have no network. It adds about 330 MB (173 MB to 508 MB); container start time is unchanged (about 0.25 s).

`langgraph` (1.2.24, with `langgraph-checkpoint` and `langchain-core` as dependencies) is there for Module 6: graphs, checkpoints and interrupts; nodes still call the raw `anthropic` SDK. It adds about 50 MB (508 MB to 558 MB). Importing it takes about 2 s under the sandbox's 1 CPU. LangSmith tracing stays off (no `LANGSMITH_*` variables are set), so it makes no network calls.

## 6. Output path: from `print()` to the browser

Output travels through a chain of pipes and async generators. Each link passes small chunks on as soon as they arrive, which is what makes the output appear live.

```mermaid
flowchart LR
    A["print() in container"] --> B["container stdout/stderr"]
    B --> C["docker CLI process<br/>(attached, no -d)"]
    C --> D["OS pipes<br/>stdout=PIPE, stderr=PIPE"]
    D --> E["pump tasks<br/>read ≤4 KB chunks"]
    E --> F["Output events<br/>DockerSandbox.run()"]
    F --> G["RunManager<br/>live.publish()"]
    G --> H["LiveRun log<br/>notify_all"]
    H --> I["SSE response<br/>data: {...}"]
    I --> J["Browser<br/>EventSource"]
```

1. **Container:** `print()` writes to stdout or stderr. `PYTHONUNBUFFERED=1` (`sandbox-image/Dockerfile`) makes Python flush each line immediately instead of collecting about 8 KB first.
2. **Engine:** `docker run` runs attached (no `-d`), so Podman/Docker forwards the container's stdout and stderr to the CLI process's own stdout and stderr, as separate streams.
3. **Pipes:** the backend starts the CLI with `stdout=PIPE, stderr=PIPE` (`app/sandbox/docker.py`). Two `pump` tasks read up to 4 KB at a time as data arrives and put each chunk on a queue. `DockerSandbox.run()` yields them as `Output` events.
4. **RunManager:** keeps a copy of each chunk for the database and calls `live.publish(...)` (`app/runs.py`). That appends the event to the run's in-memory log and wakes all listeners.
5. **SSE:** the browser holds `GET /runs/{id}/events` open. The `StreamingResponse` iterates `live.follow()` and writes one `data: {"type":"stdout","text":"..."}` line per event (`app/routers/runs.py`). This is Server-Sent Events: one long HTTP response, sent in pieces.
6. **Browser** (step 3): `new EventSource(...)` fires a message for each line, and the output panel appends the text.

- **Late joiners:** `follow()` replays from the first event, so reconnecting or opening another tab shows the full output.
- **End of stream:** `done` is the final event. After it, the stream closes.
- **After a restart:** runs no longer in memory are replayed from the database.
