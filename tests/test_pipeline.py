from itertools import islice
from pathlib import Path

import pytest

from scipub.services.pipeline import PipelineStats, batched, collect, deduplicate, parse_all
from scipub.sources.json_file import read_rows_jsonl

ROWS = [
    {"title": "Deep Learning", "author": "A", "year": "2020", "category": "cs.LG"},
    {"title": " deep   learning ", "author": "A", "year": "2020", "category": "cs.LG"},
    {"title": "", "author": "B", "year": "2021", "category": "cs.AI"},
    {"title": "Qubits", "author": "C", "year": "n.d.", "category": "quant-ph"},
    {"title": "Proteins", "author": "D", "year": "2024", "category": "q-bio"},
]


def test_invalid_rows_are_counted() -> None:
    stats = PipelineStats()
    result = list(parse_all(ROWS, stats))  # матеріалізуємо один раз
    assert len(result) == 4
    assert stats.read == 5
    assert stats.invalid == 1


def test_duplicates_are_counted() -> None:
    stats = PipelineStats()
    result = list(deduplicate(parse_all(ROWS, stats), stats))
    assert [p.title for p in result] == ["deep learning", "qubits", "proteins"]
    assert stats.duplicates == 1


def test_collect_aggregates_in_one_pass() -> None:
    stats = PipelineStats()
    collect(deduplicate(parse_all(ROWS, stats), stats), stats)
    assert stats.kept == 3
    assert stats.by_category == {"cs.LG": 1, "quant-ph": 1, "q-bio": 1}
    assert (stats.year_min, stats.year_max, stats.year_avg) == (2020, 2024, 2022)


def test_average_is_none_without_years() -> None:
    assert PipelineStats().year_avg is None


def test_batched_splits_tail() -> None:
    assert [len(b) for b in batched(range(7), 3)] == [3, 3, 1]


def test_batched_rejects_invalid_size() -> None:
    with pytest.raises(ValueError):
        list(batched(range(7), 0))


def test_preview_reads_only_requested_rows() -> None:
    stats = PipelineStats()
    list(islice(parse_all(ROWS, stats), 2))
    assert stats.read == 2


def test_malformed_line_is_skipped(tmp_path: Path) -> None:
    path = tmp_path / "broken.jsonl"
    path.write_text('{"a": 1}\n{not json}\n\n{"a": 2}\n', encoding="utf-8")
    assert list(read_rows_jsonl(path)) == [{"a": 1}, {"a": 2}]
