"""Підставний API публікацій для розробки без доступу до чужого сервісу.

Маршрути: /publications, /flaky, /throttled, /missing, /slow, /broken, /stats.
"""

import argparse
import json
import random
import sys
import threading
import time
from collections import Counter
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any
from urllib.parse import parse_qs, urlsplit

TOPICS = ["Deep Learning", "Graph Neural Networks", "Quantum Computing", "Protein Folding"]
CATEGORIES = ["cs.LG", "cs.AI", "cs.CL", "quant-ph", "q-bio"]


def make_publications(total: int) -> list[dict[str, Any]]:
    rng = random.Random(7)
    return [
        {
            "title": f"{rng.choice(TOPICS)} {i}",
            "author": f"Author {i % 50}",
            "year": rng.randint(1995, 2026),
            "primary_category": rng.choice(CATEGORIES),
        }
        for i in range(1, total + 1)
    ]


class FakeApi(ThreadingHTTPServer):
    daemon_threads = True
    request_queue_size = 128  # типова черга на 5 з'єднань стала б вузьким місцем

    def __init__(self, port: int, total: int, latency: float = 0.0) -> None:
        super().__init__(("127.0.0.1", port), Handler)
        self.publications = make_publications(total)
        self.latency = latency
        self.lock = threading.Lock()
        self.routes: Counter[str] = Counter()
        self.connections = 0

    def handle_error(self, request: Any, client_address: Any) -> None:
        """Клієнт міг піти за таймаутом: це очікувано, а не збій сервера."""
        if not isinstance(sys.exception(), ConnectionError):
            super().handle_error(request, client_address)

    def register(self, route: str) -> int:
        """Рахує звернення до маршруту й повертає номер поточного."""
        with self.lock:
            self.routes[route] += 1
            return self.routes[route]


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"  # з'єднання можна перевикористати
    wbufsize = 1 << 20  # відповідь іде одним записом, без пауз між заголовками й тілом
    server: FakeApi

    def setup(self) -> None:
        super().setup()
        with self.server.lock:
            self.server.connections += 1

    def reply(self, status: int, body: bytes, headers: dict[str, str] | None = None) -> None:
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        for name, value in (headers or {}).items():
            self.send_header(name, value)
        self.end_headers()
        self.wfile.write(body)

    def reply_json(self, status: int, data: Any, headers: dict[str, str] | None = None) -> None:
        self.reply(status, json.dumps(data, ensure_ascii=False).encode("utf-8"), headers)

    def do_GET(self) -> None:
        url = urlsplit(self.path)
        if url.path == "/stats":
            with self.server.lock:
                stats = {
                    "routes": dict(self.server.routes),
                    "requests": sum(self.server.routes.values()),
                    "connections": self.server.connections,
                }
            self.reply_json(200, stats)
            return

        number = self.server.register(url.path)
        query = parse_qs(url.query)
        time.sleep(self.server.latency)
        if url.path == "/publications":
            self.send_page(query)
        elif url.path == "/flaky":  # 500, 500, далі 200
            if number % 3:
                self.reply_json(500, {"detail": "тимчасовий збій"})
            else:
                self.send_page(query)
        elif url.path == "/throttled":  # 429, далі 200
            if number % 2:
                self.reply_json(429, {"detail": "забагато запитів"}, {"Retry-After": "1"})
            else:
                self.send_page(query)
        elif url.path == "/slow":
            time.sleep(5)
            self.send_page(query)
        elif url.path == "/broken":
            self.reply(200, b"{this is not json")
        else:
            self.reply_json(404, {"detail": "немає такого маршруту"})

    def send_page(self, query: dict[str, list[str]]) -> None:
        page = int(query.get("page", ["1"])[0])
        per_page = int(query.get("per_page", ["100"])[0])
        start = (page - 1) * per_page
        items = self.server.publications[start : start + per_page]
        self.reply_json(200, {"items": items, "total": len(self.server.publications)})

    def log_message(self, format: str, *args: Any) -> None:
        """Не друкує кожен запит: лічильники видно у /stats."""


def main() -> None:
    parser = argparse.ArgumentParser(description="Підставний API публікацій")
    parser.add_argument("--port", type=int, default=8099)
    parser.add_argument("--total", type=int, default=250)
    parser.add_argument("--latency", type=float, default=0.0, help="затримка відповіді, с")
    args = parser.parse_args()

    server = FakeApi(args.port, args.total, args.latency)
    print(f"Підставний API слухає http://127.0.0.1:{args.port}")
    print(f"Публікацій у наборі: {args.total}")
    print(f"Затримка відповіді: {args.latency * 1000:.0f} мс")
    print("Зупинити: Ctrl+C", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("Зупинено")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
