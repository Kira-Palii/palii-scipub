import asyncio
from collections import Counter
from typing import Any

import httpx
import pytest

from scipub.errors import SourceError
from scipub.services.pipeline import Pipeline
from scipub.sources import async_api
from scipub.sources.api import ApiSource
from scipub.sources.async_api import AsyncApiSource
from scipub.sources.http_client import RetryPolicy

ONE_TRY = RetryPolicy(attempts=1)


class FakeServer:
    """Підставний API: рахує звернення й найбільшу кількість одночасних запитів."""

    def __init__(
        self,
        total: int,
        report_total: bool = True,
        max_page_size: int = 1000,
        broken_page: int | None = None,
    ) -> None:
        self.rows = [{"title": f"Paper {i}", "author": "A"} for i in range(total)]
        self.report_total = report_total
        self.max_page_size = max_page_size
        self.broken_page = broken_page
        self.pages: Counter[int] = Counter()
        self.in_flight = 0
        self.peak = 0

    def answer(self, request: httpx.Request) -> httpx.Response:
        page = int(request.url.params["page"])
        size = min(int(request.url.params["per_page"]), self.max_page_size)
        self.pages[page] += 1
        if page == self.broken_page:
            return httpx.Response(404)
        body: dict[str, Any] = {"items": self.rows[(page - 1) * size : page * size]}
        if self.report_total:
            body["total"] = len(self.rows)
        return httpx.Response(200, json=body)

    async def handler(self, request: httpx.Request) -> httpx.Response:
        self.in_flight += 1
        self.peak = max(self.peak, self.in_flight)
        try:
            # перші сторінки відповідають найдовше: порядок завершення не збігається з порядком задач
            await asyncio.sleep(0.01 / int(request.url.params["page"]))
            return self.answer(request)
        finally:
            self.in_flight -= 1

    def source(self, page_size: int = 10, concurrency: int = 5) -> AsyncApiSource:
        transport = httpx.MockTransport(self.handler)
        client = httpx.AsyncClient(transport=transport, base_url="http://api.test")
        return AsyncApiSource(client, page_size=page_size, concurrency=concurrency, policy=ONE_TRY)


@pytest.mark.parametrize(
    ("total", "requests"), [(0, 1), (1, 1), (10, 1), (11, 2), (20, 2), (95, 10)]
)
def test_all_records_are_collected(total: int, requests: int) -> None:
    server = FakeServer(total)
    assert list(server.source().read()) == server.rows
    assert sum(server.pages.values()) == requests


def test_every_page_is_requested_once() -> None:
    server = FakeServer(95)
    list(server.source().read())
    assert server.pages == dict.fromkeys(range(1, 11), 1)


def test_order_matches_sequential_reading() -> None:
    server = FakeServer(95)
    transport = httpx.MockTransport(server.answer)
    with httpx.Client(transport=transport, base_url="http://api.test") as client:
        expected = list(ApiSource(client, page_size=10).read())
    assert list(server.source().read()) == expected


@pytest.mark.parametrize("concurrency", [1, 3])
def test_semaphore_limits_simultaneous_requests(concurrency: int) -> None:
    server = FakeServer(200)
    list(server.source(concurrency=concurrency).read())
    assert server.peak == concurrency


def test_smaller_server_page_does_not_lose_records() -> None:
    server = FakeServer(95, max_page_size=4)
    assert list(server.source(page_size=10).read()) == server.rows


def test_missing_total_is_clear_error() -> None:
    with pytest.raises(SourceError, match="does not report total"):
        list(FakeServer(95, report_total=False).source().read())


def test_short_first_page_does_not_need_total() -> None:
    server = FakeServer(7, report_total=False)
    assert list(server.source().read()) == server.rows


@pytest.mark.parametrize("page", [1, 2, 10])
def test_error_on_any_page_stops_collection(page: int) -> None:
    with pytest.raises(SourceError, match="HTTP 404"):
        list(FakeServer(95, broken_page=page).source().read())


def test_too_many_pages_are_rejected(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(async_api, "MAX_PAGES", 3)
    with pytest.raises(SourceError, match="more than 3 pages"):
        list(FakeServer(95).source().read())


def test_source_works_with_synchronous_pipeline() -> None:
    stats = Pipeline([FakeServer(25).source()]).run()
    assert stats.kept == 25
    assert stats.by_source == {"api": 25}
