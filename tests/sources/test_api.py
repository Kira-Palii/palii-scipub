from typing import Any

import httpx
import pytest

from scipub.errors import SourceError
from scipub.services.pipeline import Pipeline
from scipub.sources import api
from scipub.sources.api import ApiSource, make_client
from scipub.sources.http_client import RetryPolicy

FAST = RetryPolicy(attempts=2, backoff_base=0.0, jitter=0.0)


def papers(count: int, start: int = 0) -> list[dict[str, Any]]:
    return [
        {"title": f"Paper {i}", "author": "A", "year": 2024, "primary_category": "cs.LG"}
        for i in range(start, start + count)
    ]


def pages_client(pages: list[Any]) -> tuple[httpx.Client, list[httpx.Request]]:
    """Віддає сторінку за параметром page; далі йдуть порожні."""
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        number = int(request.url.params["page"])
        return httpx.Response(200, json=pages[number - 1] if number <= len(pages) else [])

    transport = httpx.MockTransport(handler)
    return httpx.Client(transport=transport, base_url="http://api.test"), seen


def source_answering(response: httpx.Response) -> ApiSource:
    transport = httpx.MockTransport(lambda _: response)
    return ApiSource(httpx.Client(transport=transport, base_url="http://api.test"), policy=FAST)


@pytest.mark.parametrize("wrap", [True, False])
def test_all_pages_are_read(wrap: bool) -> None:
    pages = [papers(2), papers(1, start=2)]
    client, seen = pages_client([{"items": p} for p in pages] if wrap else pages)
    rows = list(ApiSource(client, page_size=2, policy=FAST).read())
    assert [row["title"] for row in rows] == ["Paper 0", "Paper 1", "Paper 2"]
    assert [r.url.params["page"] for r in seen] == ["1", "2", "3"]
    assert seen[0].url.params["per_page"] == "2"


def test_reading_is_lazy() -> None:
    """Перша сторінка не має тягнути за собою решту."""
    client, seen = pages_client([papers(2), papers(2, start=2)])
    assert next(iter(ApiSource(client, policy=FAST).read()))["title"] == "Paper 0"
    assert len(seen) == 1


def test_endless_server_is_stopped(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(api, "MAX_PAGES", 3)
    source = source_answering(httpx.Response(200, json=papers(1)))
    with pytest.raises(SourceError, match="more than 3 pages"):
        list(source.read())


def test_broken_json_is_source_error() -> None:
    with pytest.raises(SourceError, match="not valid JSON") as exc:
        list(source_answering(httpx.Response(200, content=b"{oops")).read())
    assert isinstance(exc.value.__cause__, ValueError)


@pytest.mark.parametrize("payload", [{"data": []}, {"items": "x"}, "text", 5])
def test_unexpected_structure_is_source_error(payload: Any) -> None:
    with pytest.raises(SourceError, match="unexpected response structure"):
        list(source_answering(httpx.Response(200, json=payload)).read())


def test_source_works_with_pipeline() -> None:
    client, _ = pages_client([papers(2), papers(2)])  # друга сторінка повторює першу
    stats = Pipeline([ApiSource(client, policy=FAST)]).run()
    assert (stats.kept, stats.duplicates) == (2, 2)
    assert stats.by_category == {"cs.LG": 2}


def test_token_is_sent_in_header() -> None:
    with make_client("http://api.test", "secret") as client:
        assert client.headers["Authorization"] == "Bearer secret"


def test_no_header_without_token() -> None:
    with make_client("http://api.test") as client:
        assert "Authorization" not in client.headers


def test_every_timeout_is_set() -> None:
    with make_client("http://api.test") as client:
        assert None not in client.timeout.as_dict().values()
