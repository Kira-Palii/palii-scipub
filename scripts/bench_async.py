"""Друкує таблиці для ASYNC.md: прискорення збору й межа асинхронності.

Підставний сервер запускається сам: 2000 публікацій, затримка відповіді 100 мс.
"""

import asyncio
import math
import threading
import time
from collections.abc import Callable
from concurrent.futures import ProcessPoolExecutor
from functools import partial

from fake_api import FakeApi

from scipub.sources.api import ApiSource, make_client
from scipub.sources.async_api import AsyncApiSource
from scipub.sources.async_client import make_async_client

TOTAL = 2000
PAGE_SIZE = 100
LATENCY = 0.1
PAGES = TOTAL // PAGE_SIZE


def timed(run: Callable[[], object]) -> float:
    started = time.perf_counter()
    run()
    return time.perf_counter() - started


def network_experiment() -> None:
    server = FakeApi(port=0, total=TOTAL, latency=LATENCY)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    base_url = f"http://127.0.0.1:{server.server_address[1]}"

    def sequential() -> list[dict[str, object]]:
        with make_client(base_url) as client:
            return list(ApiSource(client, page_size=PAGE_SIZE).read())

    def parallel(limit: int) -> list[dict[str, object]]:
        client = make_async_client(base_url, concurrency=limit)
        return list(AsyncApiSource(client, page_size=PAGE_SIZE, concurrency=limit).read())

    expected = sequential()
    print("| Спосіб | Час, с | Прискорення | У теорії, с | Накладні витрати, с |")
    print("|---|---|---|---|---|")
    base = timed(sequential)
    print(f"| послідовно | {base:.2f} | – | {(PAGES + 1) * LATENCY:.2f} | – |", flush=True)
    for limit in (2, 5, 10, 20):
        if parallel(limit) != expected:
            raise SystemExit("паралельний збір дав інший результат")
        elapsed = timed(partial(parallel, limit))
        # перша сторінка читається окремо, решта — хвилями по limit запитів
        theory = LATENCY * (1 + math.ceil((PAGES - 1) / limit))
        print(
            f"| семафор {limit} | {elapsed:.2f} | ×{base / elapsed:.1f} "
            f"| {theory:.2f} | {elapsed - theory:.2f} |",
            flush=True,
        )
    server.shutdown()


def cpu_work(_: int = 0) -> int:
    return sum(i * i for i in range(3_000_000))


async def in_threads() -> None:
    await asyncio.gather(*(asyncio.to_thread(cpu_work) for _ in range(4)))


def cpu_experiment() -> None:
    print("\n| 4 обчислення | Час, с | Прискорення |")
    print("|---|---|---|")
    base = timed(lambda: [cpu_work() for _ in range(4)])
    print(f"| поспіль | {base:.2f} | – |", flush=True)
    elapsed = timed(lambda: asyncio.run(in_threads()))
    print(f"| у потоках (asyncio.to_thread) | {elapsed:.2f} | ×{base / elapsed:.2f} |", flush=True)
    with ProcessPoolExecutor(max_workers=4) as pool:
        list(pool.map(abs, range(4)))  # старт процесів не входить у замір
        elapsed = timed(lambda: list(pool.map(cpu_work, range(4))))
    print(f"| у процесах | {elapsed:.2f} | ×{base / elapsed:.2f} |", flush=True)


if __name__ == "__main__":
    network_experiment()
    cpu_experiment()
