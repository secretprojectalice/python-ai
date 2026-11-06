# How the LLM proxy works

Learner code calls Claude with the normal `anthropic` SDK, but **it never sees your API key**. Each live **Run** gets a short-lived **run token**. The platform's LLM proxy swaps that token for your real key, forwards the call to Anthropic, and records a trace span (tokens, cost, request and response) that shows up live in the browser.

> The proxy listens on its **own port (8001)**, served from the backend process, so live trace events go straight to the run. The platform API (8000) is never reachable from a sandbox.

## 1. Components

```mermaid
flowchart LR
    subgraph C["Sandbox container (per run)"]
        CODE["learner code<br/>anthropic.Anthropic()"]
        ENV["env:<br/>ANTHROPIC_BASE_URL = gateway<br/>ANTHROPIC_API_KEY = run token"]
    end

    subgraph NET["academy-sandbox: internal network, no internet"]
        GW["academy-llm-gateway<br/>TCP relay container"]
    end

    subgraph HOST["Backend process (host)"]
        direction TB
        PROXY["LLM proxy app<br/>own port · /v1/messages only"]
        API["Platform API<br/>port 8000 (unreachable from sandbox)"]
        RM["RunManager<br/>live event log"]
        DB[("SQLite<br/>runs.llm_token_hash<br/>api_keys (encrypted)<br/>llm_calls")]
    end

    ANT["api.anthropic.com"]
    B["Browser<br/>trace panel"]

    CODE -- "1. POST /v1/messages<br/>Bearer run token" --> GW
    GW -- "2. relay" --> PROXY
    PROXY -- "3. token → run → user<br/>decrypt real key" --> DB
    PROXY -- "4. x-api-key: real key" --> ANT
    ANT -- "5. response / SSE stream" --> PROXY
    PROXY -- "6. relay unchanged" --> CODE
    PROXY -- "7. save span (tokens, cost)" --> DB
    PROXY -- "8. trace + budget warning" --> RM
    RM -- "9. SSE events" --> B
```

| Piece | Role |
|---|---|
| `runs.py` → `RunManager.start` | Creates a random **run token** (run mode only) and stores its sha256 hash on the run. Passes `ANTHROPIC_BASE_URL` and `ANTHROPIC_API_KEY=<token>` to the container |
| `llm/proxy.py` → `proxy_app` | A separate small ASGI app exposing only `POST /v1/messages` and `/v1/messages/count_tokens`. Checks the token, swaps in the real key, relays the call |
| `llm/stream.py` → `StreamAccumulator` | While relaying a streamed response byte-for-byte, rebuilds the message (text, tool calls) and usage from the SSE events |
| `llm/pricing.py` | Price table (USD per million tokens) → estimated cost per call |
| `llm/tracing.py` | Saves an `llm_calls` row, publishes a `trace` event to the live run, and sends a `warning` event when the monthly budget is crossed |
| `sandbox/docker.py` → `prepare()` | At backend startup: creates the internal network `academy-sandbox` and starts the gateway container (both idempotent). If Docker isn't running, the API still starts and runs fail with a clear error |
| `sandbox-image/gateway.py` | Gateway container `academy-llm-gateway-<port>`, attached to the internal network and the default bridge. Relays raw TCP from `:8080` to exactly one target: `host.containers.internal:8001` |

## 2. One call, step by step

```mermaid
sequenceDiagram
    autonumber
    participant RM as RunManager
    participant C as Container (learner code)
    participant P as LLM proxy
    participant DB as SQLite
    participant A as Anthropic API
    participant B as Browser

    RM->>RM: token = random 32 bytes
    RM->>DB: insert run (llm_token_hash = sha256(token))
    RM->>C: start with ANTHROPIC_BASE_URL + ANTHROPIC_API_KEY=token
    C->>P: POST /v1/messages (Authorization: Bearer token)
    P->>DB: find run by sha256(token)
    alt unknown token or run finished
        P-->>C: 401 authentication_error
    else valid
        P->>DB: load learner's encrypted key
        P->>P: decrypt key
        P->>A: POST /v1/messages (x-api-key: real key)
        alt stream: true
            loop SSE chunks
                A-->>P: event chunk
                P->>P: accumulate usage + content
                P-->>C: same chunk, unchanged
            end
        else non-streaming
            A-->>P: JSON response
            P-->>C: same JSON
        end
        P->>DB: insert llm_calls row (tokens, cost, request, response)
        P->>RM: publish trace span
        RM-->>B: data: {"type":"trace","span":{...}}
        opt monthly budget crossed
            RM-->>B: data: {"type":"warning",...}
        end
    end
    Note over RM,DB: run ends → status no longer running → token is dead
```

## 3. Why it is built this way

| Concern | How it's handled |
|---|---|
| Key never in the sandbox | The sandbox only gets the run token. The real key is decrypted in the proxy, only for the outgoing request |
| Stolen token | Useless after the run: it only works while its run is `queued` or `running`. Only its hash is stored |
| Sandbox calling the platform API (e.g. to reveal solutions) | The proxy is a **separate app on its own port**. Sandboxes sit on an internal network whose only reachable host is the gateway, which relays to that one port. Verified by `tests/test_e2e_llm.py`: internet, `:8000` and even a direct `:8001` are blocked; only the gateway is open |
| Deterministic checks | `check` runs get **no** token and no network. Tests use recorded fixtures |
| SDK compatibility | Accepts the token as `Authorization: Bearer` (current SDKs) or `x-api-key` (older ones). Errors use Anthropic's error shape, so the SDK raises its normal typed exceptions |
| Streaming | Bytes are relayed unchanged and in real time; parsing happens on a copy |

## 4. Trace span fields
`model`, `startMs` (offset from run start), `durationMs`, `statusCode`, `inputTokens`, `outputTokens`, `cacheReadTokens`, `cacheWriteTokens`, `costUsd`, `stopReason`, `toolUses` (tool names the model asked for), `request` (the body your code sent), `response` (rebuilt when streamed). `GET /runs/{id}` also returns `totals`. `GET /profile` returns `monthSpendUsd`.

## 5. Cost estimate
Prices per million tokens (input / output / cache read): Haiku 5.5 $0.10 / $0.50 / ~$0.01 (prompts over 100K tokens: $0.50 / $2.50) · Sonnet 5.5 $2 / $10 / $0.20 · Opus 5.5 $4 / $20 / $0.20. Cache writes are charged at 1.25× input. These are **estimates**; your Anthropic Console is the source of truth.

## 6. Budget
`monthlyBudgetUsd` in the profile is a **soft** limit. When a call pushes this month's spend over it, the run gets one `warning` event. Calls are not blocked.

## 7. Tavily search
The same proxy relays web search, so your Tavily key stays out of the sandbox too.

| | |
|---|---|
| Routes | `POST /tavily/search` and `POST /tavily/extract`, forwarded to `https://api.tavily.com/search` and `/extract` with `Authorization: Bearer <your real key>`. Bodies and responses are relayed unchanged |
| Run env | Only when your profile has a Tavily key: `TAVILY_BASE_URL=<gateway>/tavily` and `TAVILY_API_KEY=<run token>` (the same token as for Anthropic). Checks never get them |
| Errors | Tavily's shape, `{"detail": {"error": "..."}}`. No Tavily key on the profile → `401` |
| Trace | Each call is a span with `endpoint` `tavily_search` or `tavily_extract`, no model and `costUsd` 0: Tavily bills in its own credits (basic search 1, advanced 2), so they don't count toward the LLM budget |
| No key | Exercises with `uses_search: true` get a `warning` at the start of the run (shown above the Output, and in the Trace tab): "No Tavily key on your profile: searching the bundled corpus. Add one on the Profile page." The exercise page shows the same hint with a link to the profile, or "Search uses Tavily with your key" when one is set |
| Key check | Saving a Tavily key calls `GET https://api.tavily.com/usage`; `401`/`403` rejects it |
