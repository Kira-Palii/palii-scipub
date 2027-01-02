from collections.abc import Iterator
from itertools import islice
from typing import Any

import pytest

from scipub.services.pipeline import Pipeline, PipelineStats, batched


class FakeSource:
    """Підставне джерело: віддає задані записи без файлів і мережі."""

    def __init__(self, rows: list[dict[str, Any]], name: str = "fake") -> None:
        self.name = name
        self._rows = rows

    def read(self) -> Iterator[dict[str, Any]]:
        yield from self._rows


ROW = {"title": "Deep Learning", "author": "Ivanenko", "year": "2024", "category": "cs.LG"}


def test_invalid_row_is_skipped_not_raised() -> None:
    stats = Pipeline([FakeSource([ROW, {"title": "", "author": "B"}])]).run()
    assert (stats.read, stats.invalid, stats.kept) == (2, 1, 1)


def test_duplicates_across_sources() -> None:
    stats = Pipeline([FakeSource([ROW], "a"), FakeSource([ROW], "b")]).run()
    assert stats.duplicates == 1
    assert stats.by_source == {"a": 1}


def test_unknown_year_is_not_an_error() -> None:
    stats = Pipeline([FakeSource([dict(ROW, year="n.d.")])]).run()
    assert stats.kept == 1 and stats.invalid == 0
    assert stats.year_avg is None


def test_year_out_of_range_is_invalid() -> None:
    stats = Pipeline([FakeSource([dict(ROW, year="-100")])]).run()
    assert stats.kept == 0 and stats.invalid == 1


def test_empty_source_gives_zero_counters() -> None:
    assert Pipeline([FakeSource([])]).run() == PipelineStats()


def test_categories_and_years_are_aggregated() -> None:
    rows = [
        ROW,
        dict(ROW, title="Qubits", year="2020", category="quant-ph"),
        dict(ROW, title="Transformers", year="2022"),
    ]
    stats = Pipeline([FakeSource(rows)]).run()
    assert stats.by_category == {"cs.LG": 2, "quant-ph": 1}
    assert (stats.year_min, stats.year_max, stats.year_avg) == (2020, 2024, 2022)


def test_preview_reads_only_requested_rows() -> None:
    rows = [dict(ROW, title=f"Paper {i}") for i in range(100)]
    stats = PipelineStats()
    assert len(list(islice(Pipeline([FakeSource(rows)]).stream(stats), 2))) == 2
    assert stats.read == 2


def test_batched_splits_tail() -> None:
    assert [len(b) for b in batched(range(7), 3)] == [3, 3, 1]


def test_batched_rejects_invalid_size() -> None:
    with pytest.raises(ValueError):
        list(batched(range(7), 0))
