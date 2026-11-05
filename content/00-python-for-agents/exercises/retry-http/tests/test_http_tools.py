import httpx
import pytest
from http_tools import get_with_retries

Outcome = int | tuple[int, str] | type[Exception]


def scripted(*outcomes: Outcome) -> tuple[httpx.Client, list[str]]:
    """A client whose server answers with `outcomes` in turn (the last one repeats)."""
    remaining = list(outcomes)
    seen: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        outcome = remaining.pop(0) if len(remaining) > 1 else remaining[0]
        seen.append(request.url.path)
        if isinstance(outcome, type):
            raise outcome("simulated network failure", request=request)  # type: ignore[call-arg]
        status, retry_after = outcome if isinstance(outcome, tuple) else (outcome, None)
        headers = {"Retry-After": retry_after} if retry_after else {}
        return httpx.Response(status, headers=headers, json={"status": status})

    return httpx.Client(base_url="https://api.test", transport=httpx.MockTransport(handler)), seen


def call(client: httpx.Client, **kwargs: object) -> tuple[httpx.Response, list[float]]:
    sleeps: list[float] = []
    response = get_with_retries(client, "/tool", sleep=sleeps.append, **kwargs)  # type: ignore[arg-type]
    return response, sleeps


def test_success_needs_one_request_and_no_waiting() -> None:
    client, seen = scripted(200)
    response, sleeps = call(client)
    assert response.status_code == 200
    assert len(seen) == 1
    assert sleeps == []


def test_retries_a_server_error_then_succeeds() -> None:
    client, seen = scripted(503, 200)
    response, sleeps = call(client)
    assert response.status_code == 200
    assert len(seen) == 2
    assert sleeps == [0.5]


def test_backoff_doubles() -> None:
    client, _ = scripted(500, 502, 408, 200)
    response, sleeps = call(client, base_delay=1.0)
    assert response.status_code == 200
    assert sleeps == [1.0, 2.0, 4.0]


def test_gives_up_after_max_attempts_and_returns_the_last_response() -> None:
    client, seen = scripted(503)
    response, sleeps = call(client, max_attempts=3)
    assert response.status_code == 503
    assert len(seen) == 3
    assert sleeps == [0.5, 1.0], "wait between attempts, never after the last one"


@pytest.mark.parametrize("status", [400, 401, 404, 422])
def test_client_errors_are_not_retried(status: int) -> None:
    client, seen = scripted(status, 200)
    response, sleeps = call(client)
    assert response.status_code == status
    assert len(seen) == 1, f"{status} will fail the same way again: don't retry it"
    assert sleeps == []


def test_retry_after_header_wins_over_backoff() -> None:
    client, _ = scripted((429, "3"), 200)
    response, sleeps = call(client)
    assert response.status_code == 200
    assert sleeps == [3.0]


@pytest.mark.parametrize("error", [httpx.ConnectError, httpx.ReadTimeout])
def test_network_errors_are_retried(error: type[Exception]) -> None:
    client, seen = scripted(error, 200)
    response, sleeps = call(client)
    assert response.status_code == 200
    assert len(seen) == 2
    assert sleeps == [0.5]


def test_network_error_on_every_attempt_is_raised() -> None:
    client, seen = scripted(httpx.ConnectError)
    with pytest.raises(httpx.ConnectError):
        call(client, max_attempts=3)
    assert len(seen) == 3
