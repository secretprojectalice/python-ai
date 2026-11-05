"""GET with retries: back off on temporary failures, give up fast on permanent ones."""

import time
from collections.abc import Callable

import httpx


def get_with_retries(
    client: httpx.Client,
    url: str,
    *,
    max_attempts: int = 4,
    base_delay: float = 0.5,
    sleep: Callable[[float], None] = time.sleep,
) -> httpx.Response:
    """GET `url`, retrying network errors, 408, 429 and 5xx with exponential backoff."""
    # TODO: try up to `max_attempts` times. Retry on httpx.TransportError and on status
    #       408, 429 or >= 500; return any other response at once. Wait with `sleep(...)`:
    #       the Retry-After header if present, else base_delay * 2 ** (attempt - 1).
    #       Never sleep after the last attempt (see the task for what to return then).
    raise NotImplementedError
