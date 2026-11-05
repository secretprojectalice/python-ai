"""GET with retries: back off on temporary failures, give up fast on permanent ones."""

import time
from collections.abc import Callable

import httpx

RETRY_STATUSES = {408, 429}


def is_retryable(status: int) -> bool:
    return status in RETRY_STATUSES or status >= 500


def get_with_retries(
    client: httpx.Client,
    url: str,
    *,
    max_attempts: int = 4,
    base_delay: float = 0.5,
    sleep: Callable[[float], None] = time.sleep,
) -> httpx.Response:
    """GET `url`, retrying network errors, 408, 429 and 5xx with exponential backoff."""
    for attempt in range(1, max_attempts + 1):
        last = attempt == max_attempts
        try:
            response = client.get(url)
        except httpx.TransportError:
            if last:
                raise
            sleep(base_delay * 2 ** (attempt - 1))
            continue
        if not is_retryable(response.status_code) or last:
            return response
        retry_after = response.headers.get("Retry-After")
        sleep(float(retry_after) if retry_after else base_delay * 2 ** (attempt - 1))
    raise AssertionError("unreachable")
