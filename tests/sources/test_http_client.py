from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from email.utils import format_datetime

import httpx
import pytest

from scipub.errors import SourceError
from scipub.sources.http_client import RetryPolicy, get_with_retries, retry_after

EXACT = RetryPolicy(attempts=4, backoff_base=0.5, backoff_max=8.0, jitter=0.0)


class Recorder:
    """Замість справжнього очікування запам'ятовує, скільки б ми спали."""

    def __init__(self) -> None:
        self.waits: list[float] = []

    def __call__(self, seconds: float) -> None:
        self.waits.append(seconds)


def client_returning(
    *answers: httpx.Response | Exception,
) -> tuple[httpx.Client, list[httpx.Request]]:
    """Клієнт, який віддає задані відповіді по черзі; остання повторюється."""
    queue = list(answers)
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        answer = queue.pop(0) if len(queue) > 1 else queue[0]
        if isinstance(answer, Exception):
            raise answer
        return answer

    transport = httpx.MockTransport(handler)
    return httpx.Client(transport=transport, base_url="http://api.test"), seen


def status(code: int, **headers: str) -> httpx.Response:
    return httpx.Response(
        code, headers={k.replace("_", "-"): v for k, v in headers.items()}, json=[]
    )


def test_success_takes_one_request() -> None:
    client, seen = client_returning(status(200))
    sleep = Recorder()
    assert get_with_retries(client, "/publications", EXACT, sleep=sleep).status_code == 200
    assert len(seen) == 1 and sleep.waits == []


@pytest.mark.parametrize("code", [429, 500, 502, 503, 504])
def test_temporary_failure_is_retried(code: int) -> None:
    client, seen = client_returning(status(code), status(200))
    get_with_retries(client, "/publications", EXACT, sleep=Recorder())
    assert len(seen) == 2


@pytest.mark.parametrize("code", [400, 401, 403, 404, 422])
def test_client_error_is_not_retried(code: int) -> None:
    client, seen = client_returning(status(code))
    with pytest.raises(SourceError, match=f"HTTP {code}"):
        get_with_retries(client, "/publications", EXACT, sleep=Recorder())
    assert len(seen) == 1


@pytest.mark.parametrize(
    "error", [httpx.ConnectError("refused"), httpx.ReadTimeout("slow"), httpx.ReadError("cut")]
)
def test_network_error_is_retried_and_kept_as_cause(error: Exception) -> None:
    client, seen = client_returning(error)
    with pytest.raises(SourceError, match="gave up after 4 attempts") as exc:
        get_with_retries(client, "/publications", EXACT, sleep=Recorder())
    assert len(seen) == 4
    assert exc.value.__cause__ is error


def test_permanent_request_error_is_not_retried() -> None:
    client, seen = client_returning(httpx.TooManyRedirects("loop"))
    with pytest.raises(SourceError, match="loop"):
        get_with_retries(client, "/publications", EXACT, sleep=Recorder())
    assert len(seen) == 1


def test_last_status_is_kept_as_cause() -> None:
    client, _ = client_returning(status(503))
    with pytest.raises(SourceError) as exc:
        get_with_retries(client, "/publications", EXACT, sleep=Recorder())
    assert "HTTP 503" in str(exc.value.__cause__)


def test_backoff_grows_exponentially() -> None:
    client, _ = client_returning(status(500))
    sleep = Recorder()
    with pytest.raises(SourceError):
        get_with_retries(client, "/publications", EXACT, sleep=sleep)
    assert sleep.waits == [0.5, 1.0, 2.0]  # після останньої спроби не чекаємо


def test_backoff_is_limited() -> None:
    assert EXACT.delay(10) == 8.0


def test_jitter_stays_within_bounds() -> None:
    policy = RetryPolicy(backoff_base=1.0, jitter=0.1)
    assert all(1.0 <= policy.delay(1) <= 1.1 for _ in range(100))


@pytest.mark.parametrize(("value", "expected"), [("3", 3.0), ("0", 0.0), ("-5", 0.0)])
def test_retry_after_in_seconds_beats_backoff(value: str, expected: float) -> None:
    client, _ = client_returning(status(429, Retry_After=value), status(200))
    sleep = Recorder()
    get_with_retries(client, "/publications", EXACT, sleep=sleep)
    assert sleep.waits == [expected]


def test_retry_after_as_date() -> None:
    moment = datetime.now(UTC) + timedelta(seconds=30)
    wait = retry_after(status(503, Retry_After=format_datetime(moment, usegmt=True)))
    assert wait is not None and 28 <= wait <= 30


def test_retry_after_date_without_zone_is_utc() -> None:
    moment = datetime.now(UTC) + timedelta(seconds=30)
    wait = retry_after(status(503, Retry_After=moment.strftime("%a, %d %b %Y %H:%M:%S -0000")))
    assert wait is not None and 28 <= wait <= 30


@pytest.mark.parametrize("make", [lambda: status(429), lambda: status(429, Retry_After="soon")])
def test_missing_or_broken_retry_after_is_ignored(make: Callable[[], httpx.Response]) -> None:
    assert retry_after(make()) is None


def test_too_long_retry_after_stops_at_once() -> None:
    client, seen = client_returning(status(429, Retry_After="300"))
    sleep = Recorder()
    with pytest.raises(SourceError, match="wait 300 s"):
        get_with_retries(client, "/publications", EXACT, sleep=sleep)
    assert len(seen) == 1 and sleep.waits == []
