"""Асинхронний запит. Політика повторів спільна із синхронним клієнтом."""

import asyncio
import logging
from collections.abc import Awaitable, Callable, Mapping

import httpx

from ..errors import SourceError
from .http_client import DEFAULT_TIMEOUT, RETRYABLE_STATUS, RetryPolicy, default_headers

logger = logging.getLogger(__name__)

Sleeper = Callable[[float], Awaitable[None]]


def make_async_client(base_url: str, token: str = "", concurrency: int = 10) -> httpx.AsyncClient:
    """Пул з'єднань дорівнює межі семафора: не бракує й не створюється зайвих."""
    return httpx.AsyncClient(
        base_url=base_url,
        headers=default_headers(token),
        timeout=DEFAULT_TIMEOUT,
        limits=httpx.Limits(max_connections=concurrency, max_keepalive_connections=concurrency),
        follow_redirects=True,
    )


async def aget_with_retries(
    client: httpx.AsyncClient,
    url: str,
    policy: RetryPolicy,
    params: Mapping[str, str | int] | None = None,
    sleep: Sleeper = asyncio.sleep,
) -> httpx.Response:
    last_error: Exception | None = None
    for attempt in range(1, policy.attempts + 1):
        try:
            response = await client.get(url, params=params)
        except httpx.TransportError as exc:
            last_error = exc
            wait = policy.delay(attempt)
        except httpx.RequestError as exc:
            raise SourceError(f"{url}: {exc}") from exc
        else:
            if response.status_code not in RETRYABLE_STATUS:
                if response.is_error:
                    raise SourceError(f"{url} -> HTTP {response.status_code}")
                return response
            last_error = SourceError(f"{url} -> HTTP {response.status_code}")
            wait = policy.wait_for(response, attempt)
        if attempt < policy.attempts:
            logger.debug("%s: attempt %d failed, waiting %.2f s", url, attempt, wait)
            await sleep(wait)  # цикл подій тим часом виконує інші задачі
    raise SourceError(f"{url}: gave up after {policy.attempts} attempts") from last_error
