---
id: m0-retry-http
lesson: m0-http
title: Retry with backoff
timeout_s: 30
hints:
  - "Loop `for attempt in range(1, max_attempts + 1):` and compute `last = attempt == max_attempts`. Inside, `try: response = client.get(url)` and `except httpx.TransportError:` (connection errors and timeouts both inherit from it)."
  - "After a response: `if status not in (408, 429) and status < 500, or it's the last attempt: return response`. Otherwise wait and loop again. On a network error: `if last: raise`, else wait and `continue`."
  - "The wait: `retry_after = response.headers.get(\"Retry-After\")`, then `sleep(float(retry_after) if retry_after else base_delay * 2 ** (attempt - 1))`. Call the `sleep` parameter, not `time.sleep`, so the tests can record the waits."
---
Your agent's tools call flaky APIs. Write the retry helper they all share.

Edit **`http_tools.py`** and implement `get_with_retries(client, url, *, max_attempts, base_delay, sleep)`:

1. Send `client.get(url)`, up to `max_attempts` times in total.
2. **Retry** on network errors (`httpx.TransportError`) and on status `408`, `429` or `5xx`.
3. **Don't retry** anything else: return that response at once (a `200`, but also a `404`).
4. Between attempts, wait with the `sleep` parameter (not `time.sleep` directly):
   - the `Retry-After` header's value in seconds, if the response has one;
   - otherwise `base_delay * 2 ** (attempt - 1)`: 0.5 s, 1 s, 2 s... with the default.
5. Never wait after the last attempt. Then return the last response, or re-raise the last network error.

**Run** calls three fake APIs (flaky, wrong URL, down) and prints every attempt with its timing. **Check** runs the hidden tests.
