"""Run me: call three fake APIs (flaky, wrong URL, down) through your retry helper."""

import time

import httpx

from http_tools import get_with_retries

# What each fake API answers, in turn (the last answer repeats).
SCRIPTS: dict[str, list[int | tuple[int, str] | str]] = {
    "/weather": [503, (429, "1"), 200],
    "/wrong-url": [404],
    "/down": ["down"],
}
BODIES = {200: {"city": "Kyiv", "temp_c": 14}, 404: {"error": "not found"}}
start = time.perf_counter()


def fake_api(request: httpx.Request) -> httpx.Response:
    script = SCRIPTS[request.url.path]
    outcome = script.pop(0) if len(script) > 1 else script[0]
    stamp = f"  [{time.perf_counter() - start:3.1f}s] GET {request.url.path} ->"
    if outcome == "down":
        print(stamp, "connection refused")
        raise httpx.ConnectError("connection refused", request=request)
    status, retry_after = outcome if isinstance(outcome, tuple) else (outcome, "")
    print(stamp, status, f"(Retry-After: {retry_after})" if retry_after else "")
    headers = {"Retry-After": retry_after} if retry_after else {}
    return httpx.Response(status, headers=headers, json=BODIES.get(status, {"error": "try later"}))


with httpx.Client(base_url="https://api.example.com", transport=httpx.MockTransport(fake_api)) as client:
    for path in SCRIPTS:
        print(f"{path}:")
        try:
            r = get_with_retries(client, path, base_delay=0.25)
            print(f"  => {r.status_code} {r.json()}\n")
        except httpx.TransportError as e:
            print(f"  => gave up after retries: {type(e).__name__}: {e}\n")
