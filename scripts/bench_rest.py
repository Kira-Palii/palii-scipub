"""Друкує таблицю для REST.md: скільки важить і триває сторінка за різних limit."""

import time

from fastapi.testclient import TestClient

from scipub.api.app import create_app

REPEAT = 30


def main() -> None:
    print("| Запит | Розмір, байт | Найкращий час, мс |")
    print("|---|---|---|")
    with TestClient(create_app()) as client:
        for limit in (20, 100):
            url = f"/publications?limit={limit}"
            times = []
            for _ in range(REPEAT):
                started = time.perf_counter()
                response = client.get(url)
                times.append(time.perf_counter() - started)
            response.raise_for_status()
            print(f"| `GET {url}` | {len(response.content)} | {min(times) * 1000:.1f} |")


if __name__ == "__main__":
    main()
