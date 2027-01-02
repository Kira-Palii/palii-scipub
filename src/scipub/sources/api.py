"""Джерело, що читає публікації з HTTP-API сторінками."""

import logging
from collections.abc import Iterator
from typing import Any

import httpx

from ..errors import SourceError
from .http_client import DEFAULT_TIMEOUT, RetryPolicy, default_headers, get_with_retries

logger = logging.getLogger(__name__)

MAX_PAGES = 10_000


def make_client(base_url: str, token: str = "") -> httpx.Client:
    """Один клієнт на весь прогін: з'єднання перевикористовуються."""
    return httpx.Client(
        base_url=base_url,
        headers=default_headers(token),
        timeout=DEFAULT_TIMEOUT,
        follow_redirects=True,
    )


def decode_json(response: httpx.Response, path: str) -> Any:
    try:
        return response.json()
    except ValueError as exc:
        raise SourceError(f"{path}: response is not valid JSON") from exc


def extract_items(payload: Any, path: str) -> list[dict[str, Any]]:
    """Приймає список або об'єкт із полем items; решту вважає помилкою."""
    items = payload.get("items") if isinstance(payload, dict) else payload
    if not isinstance(items, list):
        raise SourceError(f"{path}: unexpected response structure")
    return items


class ApiSource:
    """Читає публікації сторінками, доки сервер їх віддає."""

    name = "api"

    def __init__(
        self,
        client: httpx.Client,
        path: str = "/publications",
        page_size: int = 100,
        policy: RetryPolicy | None = None,
    ) -> None:
        self._client = client
        self._path = path
        self._page_size = page_size
        self._policy = policy or RetryPolicy()

    def read(self) -> Iterator[dict[str, Any]]:
        for page in range(1, MAX_PAGES + 1):
            items = self._fetch_page(page)
            if not items:
                logger.info("page %d is empty, reading finished", page)
                return
            logger.debug("page %d: %d records", page, len(items))
            yield from items
        raise SourceError(f"{self._path}: more than {MAX_PAGES} pages")

    def _fetch_page(self, page: int) -> list[dict[str, Any]]:
        params = {"page": page, "per_page": self._page_size}
        response = get_with_retries(self._client, self._path, self._policy, params)
        return extract_items(decode_json(response, self._path), self._path)
