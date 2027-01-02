"""Джерело, що збирає сторінки API паралельно."""

import asyncio
import logging
import math
from collections.abc import Iterator
from dataclasses import dataclass
from typing import Any

import httpx

from ..errors import SourceError
from .api import MAX_PAGES, decode_json, extract_items
from .async_client import aget_with_retries
from .http_client import RetryPolicy

logger = logging.getLogger(__name__)


@dataclass(frozen=True, slots=True)
class FetchedPage:
    items: list[dict[str, Any]]
    total: int | None


class AsyncApiSource:
    """Асинхронність лишається всередині: назовні це звичайне джерело з name і read."""

    name = "api"

    def __init__(
        self,
        client: httpx.AsyncClient,
        path: str = "/publications",
        page_size: int = 100,
        concurrency: int = 10,
        policy: RetryPolicy | None = None,
    ) -> None:
        self._client = client
        self._path = path
        self._page_size = page_size
        self._concurrency = concurrency
        self._policy = policy or RetryPolicy()

    def read(self) -> Iterator[dict[str, Any]]:
        """Міст у синхронний світ: конвеєр не знає про асинхронність."""
        yield from asyncio.run(self._collect())

    async def _collect(self) -> list[dict[str, Any]]:
        async with self._client:
            return await self.fetch_all()

    async def fetch_all(self) -> list[dict[str, Any]]:
        """Збирає всі сторінки; повертає записи в порядку сторінок."""
        first = await self._fetch_page(1)
        pages = self._page_count(first)
        if pages <= 1:
            return first.items

        semaphore = asyncio.Semaphore(self._concurrency)

        async def one(number: int) -> list[dict[str, Any]]:
            async with semaphore:  # не більше concurrency запитів одночасно
                return (await self._fetch_page(number)).items

        logger.info("pages: %d, simultaneous requests: %d", pages, self._concurrency)
        rest = await asyncio.gather(*(one(number) for number in range(2, pages + 1)))
        items = list(first.items)
        for page_items in rest:  # порядок gather збігається з порядком задач
            items.extend(page_items)
        return items

    def _page_count(self, first: FetchedPage) -> int:
        size = len(first.items)
        if first.total is None:
            if size < self._page_size:
                return 1  # неповна перша сторінка — єдина
            raise SourceError(f"{self._path}: server does not report total, use sequential reading")
        if size == 0 or first.total <= size:
            return 1
        # сервер міг віддати менше, ніж просили, тому рахуємо за справжнім розміром сторінки
        pages = math.ceil(first.total / size)
        if pages > MAX_PAGES:
            raise SourceError(f"{self._path}: more than {MAX_PAGES} pages")
        return pages

    async def _fetch_page(self, page: int) -> FetchedPage:
        params = {"page": page, "per_page": self._page_size}
        response = await aget_with_retries(self._client, self._path, self._policy, params)
        payload = decode_json(response, self._path)
        total = payload.get("total") if isinstance(payload, dict) else None
        return FetchedPage(
            items=extract_items(payload, self._path),
            total=total if isinstance(total, int) else None,
        )
