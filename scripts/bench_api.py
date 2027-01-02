"""Друкує таблиці для API.md: сценарії повторів і ціна HTTP-клієнта.

Підставний сервер запускається сам на вільному порту.
"""

import threading
import time
from collections.abc import Callable

import httpx
from fake_api import FakeApi

from scipub.errors import SourceError
from scipub.sources.api import ApiSource, make_client
from scipub.sources.http_client import RetryPolicy

REQUESTS = 200


def reset(server: FakeApi) -> None:
    with server.lock:
        server.routes.clear()
        server.connections = 0


def read_route(base_url: str, route: str) -> str:
    """Читає перший запис маршруту й описує результат."""
    policy = RetryPolicy(attempts=2) if route == "/slow" else RetryPolicy()
    with make_client(base_url) as client:
        if route == "/slow":
            client.timeout = httpx.Timeout(2.0)
        try:
            next(iter(ApiSource(client, path=route, policy=policy).read()))
        except SourceError as exc:
            if exc.__cause__ is None:
                return "SourceError без повторів"
            return f"SourceError ← {type(exc.__cause__).__name__}"
    return "успіх"


def read_all(base_url: str) -> str:
    with make_client(base_url) as client:
        return f"{len(list(ApiSource(client).read()))} записів"


def main() -> None:
    server = FakeApi(port=0, total=250)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    base_url = f"http://127.0.0.1:{server.server_address[1]}"

    scenarios: list[tuple[str, Callable[[], str]]] = [
        ("250 записів, сторінки по 100", lambda: read_all(base_url)),
        ("500, 500, потім 200", lambda: read_route(base_url, "/flaky")),
        ("429 з Retry-After: 1", lambda: read_route(base_url, "/throttled")),
        ("404", lambda: read_route(base_url, "/missing")),
        ("читання довше за таймаут 2 с", lambda: read_route(base_url, "/slow")),
        ("200 з битим JSON", lambda: read_route(base_url, "/broken")),
    ]
    print("| Сценарій | Запитів | Час, с | Результат |")
    print("|---|---|---|---|")
    for name, run in scenarios:
        reset(server)
        started = time.perf_counter()
        result = run()
        elapsed = time.perf_counter() - started
        print(f"| {name} | {sum(server.routes.values())} | {elapsed:.2f} | {result} |", flush=True)

    print("\n| Спосіб | Запитів | TCP-з'єднань | Час, с |")
    print("|---|---|---|---|")
    reset(server)
    started = time.perf_counter()
    with make_client(base_url) as client:
        for _ in range(REQUESTS):
            client.get("/publications", params={"per_page": 1})
    elapsed = time.perf_counter() - started
    print(f"| один клієнт на всі запити | {REQUESTS} | {server.connections} | {elapsed:.2f} |")
    reset(server)
    started = time.perf_counter()
    for _ in range(REQUESTS):
        with make_client(base_url) as client:
            client.get("/publications", params={"per_page": 1})
    elapsed = time.perf_counter() - started
    print(f"| новий клієнт на кожен запит | {REQUESTS} | {server.connections} | {elapsed:.2f} |")
    server.shutdown()


if __name__ == "__main__":
    main()
