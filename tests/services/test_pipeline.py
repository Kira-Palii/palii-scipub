from collections.abc import Iterable, Iterator
from itertools import islice
from typing import Any

import pytest

from scipub.domain.models import Publication
from scipub.services.pipeline import Pipeline, PipelineStats, batched, parse_all
from tests.conftest import FakeSource


def test_invalid_row_is_skipped_not_raised(row: dict[str, Any]) -> None:
    stats = Pipeline([FakeSource([row, {"title": "", "author": "B"}])]).run()
    assert (stats.read, stats.invalid, stats.kept) == (2, 1, 1)


def test_duplicates_across_sources(row: dict[str, Any]) -> None:
    stats = Pipeline([FakeSource([row], "a"), FakeSource([row], "b")]).run()
    assert stats.duplicates == 1
    assert stats.by_source == {"a": 1}


def test_unknown_year_is_not_an_error(row: dict[str, Any]) -> None:
    stats = Pipeline([FakeSource([dict(row, year="n.d.")])]).run()
    assert stats.kept == 1 and stats.invalid == 0
    assert stats.year_avg is None


def test_year_out_of_range_is_invalid(row: dict[str, Any]) -> None:
    stats = Pipeline([FakeSource([dict(row, year="-100")])]).run()
    assert stats.kept == 0 and stats.invalid == 1


def test_empty_source_gives_zero_counters() -> None:
    assert Pipeline([FakeSource([])]).run() == PipelineStats()


def test_categories_and_years_are_aggregated(row: dict[str, Any]) -> None:
    rows = [
        row,
        dict(row, title="Qubits", year="2020", category="quant-ph"),
        dict(row, title="Transformers", year="2022"),
    ]
    stats = Pipeline([FakeSource(rows)]).run()
    assert stats.by_category == {"cs.LG": 2, "quant-ph": 1}
    assert (stats.year_min, stats.year_max, stats.year_avg) == (2020, 2024, 2022)


def test_preview_reads_only_requested_rows(row: dict[str, Any]) -> None:
    rows = [dict(row, title=f"Paper {i}") for i in range(100)]
    stats = PipelineStats()
    assert len(list(islice(Pipeline([FakeSource(rows)]).stream(stats), 2))) == 2
    assert stats.read == 2


def test_batched_splits_tail() -> None:
    assert [len(b) for b in batched(range(7), 3)] == [3, 3, 1]


def test_batched_rejects_invalid_size() -> None:
    with pytest.raises(ValueError):
        list(batched(range(7), 0))


def test_rows_fixture_gives_expected_counters(rows: list[dict[str, Any]]) -> None:
    stats = Pipeline([FakeSource(rows)]).run()
    assert (stats.read, stats.invalid, stats.duplicates, stats.kept) == (4, 1, 1, 2)


def test_parse_all_is_lazy(row: dict[str, Any]) -> None:
    """Нескінченне джерело: якщо етап збере список, тест зависне."""
    consumed = 0

    def endless() -> Iterator[dict[str, Any]]:
        nonlocal consumed
        while True:
            consumed += 1
            yield row

    taken = list(islice(parse_all(endless(), PipelineStats()), 3))
    assert len(taken) == 3
    assert consumed == 3


class FakeRepository:
    """Підставне сховище: тримає записане в пам'яті."""

    def __init__(self) -> None:
        self.saved: list[Publication] = []

    def add_many(self, publications: Iterable[Publication]) -> int:
        self.saved.extend(publications)
        return len(self.saved)

    def count(self) -> int:
        return len(self.saved)

    def by_category(self, category: str) -> list[Publication]:
        return [p for p in self.saved if p.category == category]

    def top_categories(self, limit: int = 5) -> list[tuple[str, int]]:
        return []

    def average_year(self) -> float | None:
        return None


def test_run_into_writes_unique_publications(rows: list[dict[str, Any]]) -> None:
    repository = FakeRepository()
    stats = Pipeline([FakeSource(rows)]).run_into(repository)
    assert [p.title for p in repository.saved] == ["deep learning", "qubits"]
    assert (stats.stored, stats.kept, stats.duplicates) == (2, 2, 1)
