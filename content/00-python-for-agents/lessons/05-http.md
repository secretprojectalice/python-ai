---
id: m0-http
title: HTTP, JSON and retries
minutes: 15
---
# HTTP, JSON and retries

> **Why this matters for agents:** most tools are HTTP calls: a search API, a weather service, your company's backend. The model API itself is HTTP too. Networks fail, APIs get rate-limited, servers get overloaded. An agent that crashes on the first `503` is useless; one that retries blindly can hammer a struggling service or repeat a payment. You need to know **what** to retry and **how** to wait.

## HTTP calls with `httpx`

`httpx` is the modern HTTP client for Python (the Anthropic SDK is built on the same design). Use a `Client` to reuse connections, and always set a timeout:

```python
import httpx

with httpx.Client(base_url="https://api.example.com", timeout=10.0) as client:
    r = client.get("/search", params={"q": "agent memory"})
    r.raise_for_status()        # raises httpx.HTTPStatusError on 4xx/5xx
    data = r.json()             # parse the JSON body into dicts and lists

    r = client.post("/notes", json={"title": "MCP", "tags": ["agents"]})  # json= sends JSON
```

Without `timeout=`, httpx waits 5 seconds by default. `httpx.AsyncClient` has the same API with `await`, for async code.

## JSON in and out

```python
import json

text = json.dumps({"city": "Kyiv", "days": 3})   # dict -> str
args = json.loads(text)                          # str -> dict

json.loads("{city: Kyiv}")    # raises json.JSONDecodeError: keys must be in double quotes
```

Never trust the shape of JSON you didn't produce, whether it comes from an API or from a model. Validate it with Pydantic (lesson 0.1): `Forecast.model_validate(r.json())`.

## What to retry

The status code tells you whether trying again can help:

| Response | Meaning | Retry? |
|---|---|---|
| `200`–`299` | success | no need |
| `400`, `401`, `403`, `404`, `422` | your request is wrong | **no**: it will fail the same way |
| `408` | request timeout | yes |
| `429` | rate limited: too many requests | **yes, after waiting** |
| `500`, `502`, `503`, `504`, `529` | server trouble (`529` = Anthropic API overloaded) | yes |
| connection error, timeout | network trouble | yes |

Retrying a wrong request only wastes time and quota. And be careful with requests that **change** something (charging a card, sending an email): retry them only if the API makes repeats safe, for example with an idempotency key.

## How to wait: exponential backoff

Retrying immediately makes things worse for a server that's already overloaded. Instead, **double** the wait after each failure: 0.5 s, 1 s, 2 s, 4 s... If the response has a `Retry-After` header, the server is telling you how many seconds to wait; obey it.

```python
import random
import time

for attempt in range(1, max_attempts + 1):
    r = client.get(url)
    if r.status_code != 429 and r.status_code < 500:
        break                                       # success, or an error retrying won't fix
    if attempt < max_attempts:
        delay = base_delay * 2 ** (attempt - 1)     # 0.5, 1, 2, ...
        time.sleep(delay * random.uniform(0.75, 1.0))   # jitter
```

The **jitter** (a little randomness) matters when many clients fail at the same moment: without it, they all retry in lockstep and overload the server again.

## The SDK already does this

The Anthropic SDK retries for you: by default 2 retries on connection errors, `408`, `409`, `429` and `5xx`, with exponential backoff, jitter, and respect for `Retry-After`. You can tune it:

```python
from anthropic import Anthropic

client = Anthropic(max_retries=5, timeout=60.0)
```

So you won't wrap model calls in your own retry loop. You **will** write retries for your own tools, which is this lesson's exercise.

## Key points

- Use an `httpx.Client` with an explicit `timeout`; `raise_for_status()` turns 4xx/5xx into exceptions.
- `json.loads` / `json.dumps` convert between text and Python; validate untrusted JSON with Pydantic.
- Retry network errors, `408`, `429` and `5xx`; never retry other `4xx`.
- Back off exponentially with jitter, and obey `Retry-After`.
- The Anthropic SDK retries model calls for you; your tools need their own retries.
