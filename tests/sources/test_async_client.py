import asyncio
from collections.abc import Callable

import httpx
import pytest

from scipub.errors import SourceError
from scipub.sources.async_client import aget_with_retries, make_async_client
from scipub.sources.http_client import RetryPolicy

EXACT = RetryPolicy(attempts=4, backoff_base=0.5, backoff_max=8.0, jitter=0.0)


class Recorder:
    """Віддає відповіді по черзі й запам'ятовує паузи замість справжнього очікування."""

    def __init__(self, *answers: httpx.Response | Exception) -> None:
        self._queue = list(answers)
        self.requests = 0
        self.waits: list[float] = []

    async def handler(self, _request: httpx.Request) -> httpx.Response:
        self.requests += 1
        answer = self._queue.pop(0) if len(self._queue) > 1 else self._queue[0]
        if isinstance(answer, Exception):
            raise answer
        return answer

    async def sleep(self, seconds: float) -> None:
        self.waits.append(seconds)

    def get(self) -> httpx.Response:
        async def run() -> httpx.Response:
            transport = httpx.MockTransport(self.handler)
            async with httpx.AsyncClient(transport=transport, base_url="http://api.test") as client:
                return await aget_with_retries(client, "/publications", EXACT, sleep=self.sleep)

        return asyncio.run(run())


def test_success_takes_one_request() -> None:
    recorder = Recorder(httpx.Response(200))
    assert recorder.get().status_code == 200
    assert (recorder.requests, recorder.waits) == (1, [])


@pytest.mark.parametrize("code", [429, 500, 502, 503, 504])
def test_temporary_failure_is_retried(code: int) -> None:
    recorder = Recorder(httpx.Response(code), httpx.Response(200))
    recorder.get()
    assert recorder.requests == 2


@pytest.mark.parametrize("code", [400, 401, 403, 404, 422])
def test_client_error_is_not_retried(code: int) -> None:
    recorder = Recorder(httpx.Response(code))
    with pytest.raises(SourceError, match=f"HTTP {code}"):
        recorder.get()
    assert recorder.requests == 1


@pytest.mark.parametrize("error", [httpx.ConnectError("refused"), httpx.ReadTimeout("slow")])
def test_network_error_is_retried_and_kept_as_cause(error: Exception) -> None:
    recorder = Recorder(error)
    with pytest.raises(SourceError, match="gave up after 4 attempts") as exc:
        recorder.get()
    assert recorder.requests == 4
    assert exc.value.__cause__ is error


def test_permanent_request_error_is_not_retried() -> None:
    recorder = Recorder(httpx.TooManyRedirects("loop"))
    with pytest.raises(SourceError, match="loop"):
        recorder.get()
    assert recorder.requests == 1


def test_backoff_is_the_same_as_in_sync_client() -> None:
    recorder = Recorder(httpx.Response(500))
    with pytest.raises(SourceError):
        recorder.get()
    assert recorder.waits == [0.5, 1.0, 2.0]


def test_retry_after_beats_backoff() -> None:
    recorder = Recorder(httpx.Response(429, headers={"Retry-After": "3"}), httpx.Response(200))
    recorder.get()
    assert recorder.waits == [3.0]


def test_waiting_does_not_block_the_event_loop() -> None:
    """Пауза між спробами має звільняти цикл подій для інших задач."""
    order: list[str] = []
    policy = RetryPolicy(attempts=2, backoff_base=0.05, jitter=0.0)
    answers = [httpx.Response(500), httpx.Response(200)]
    transport = httpx.MockTransport(lambda _: answers.pop(0))

    async def request() -> None:
        async with httpx.AsyncClient(transport=transport, base_url="http://api.test") as client:
            await aget_with_retries(client, "/publications", policy)
        order.append("запит")

    async def neighbour() -> None:
        await asyncio.sleep(0.01)
        order.append("сусідня задача")

    async def run() -> None:
        await asyncio.gather(request(), neighbour())

    asyncio.run(run())
    assert order == ["сусідня задача", "запит"]


@pytest.mark.parametrize(
    ("token", "check"),
    [
        ("secret", lambda headers: headers["Authorization"] == "Bearer secret"),
        ("", lambda headers: "Authorization" not in headers),
    ],
)
def test_token_header(token: str, check: Callable[[httpx.Headers], bool]) -> None:
    assert check(make_async_client("http://api.test", token).headers)
