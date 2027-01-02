"""Спільні фікстури й підставне джерело: pytest підхоплює цей файл сам."""

import json
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest

SETTINGS = ("DATA_PATH", "DB_PATH", "LOG_LEVEL", "BATCH_SIZE", "API_BASE_URL", "API_TOKEN")


class FakeSource:
    """Підставне джерело: віддає задані записи без файлів і мережі."""

    def __init__(self, rows: list[dict[str, Any]], name: str = "fake") -> None:
        self.name = name
        self._rows = rows

    def read(self) -> Iterator[dict[str, Any]]:
        yield from self._rows


@pytest.fixture(autouse=True)
def isolated_settings(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Тест не бачить ні локального .env, ні змінних середовища розробника."""
    monkeypatch.chdir(tmp_path)
    for name in SETTINGS:
        monkeypatch.delenv(name, raising=False)


@pytest.fixture
def row() -> dict[str, Any]:
    """Один коректний сирий запис."""
    return {"title": "Deep Learning", "author": "Ivanenko", "year": "2024", "category": "cs.LG"}


@pytest.fixture
def rows(row: dict[str, Any]) -> list[dict[str, Any]]:
    """1 коректний, 1 дублікат, 1 битий, 1 без року: прочитано 4, збережено 2."""
    return [
        row,
        {"title": " deep   learning ", "author": "Ivanenko", "year": "2024", "category": "cs.LG"},
        {"title": "", "author": "Petrenko", "year": "2021", "category": "cs.AI"},
        {"title": "Qubits", "author": "Bondar", "year": "n.d.", "category": "quant-ph"},
    ]


@pytest.fixture
def jsonl_file(tmp_path: Path, rows: list[dict[str, Any]]) -> Path:
    """Тимчасовий .jsonl, який зникає разом із tmp_path."""
    path = tmp_path / "publications.jsonl"
    body = "\n".join(json.dumps(item, ensure_ascii=False) for item in rows)
    path.write_text(body + "\n", encoding="utf-8")
    return path
