from pathlib import Path

from scipub.sources.csv_file import CsvSource
from scipub.sources.json_array import JsonSource
from scipub.sources.jsonl import JsonlSource


def test_jsonl_skips_malformed_and_empty_lines(tmp_path: Path) -> None:
    path = tmp_path / "broken.jsonl"
    path.write_text('{"a": 1}\n{not json}\n\n{"a": 2}\n', encoding="utf-8")
    assert list(JsonlSource(path).read()) == [{"a": 1}, {"a": 2}]


def test_json_array_is_read(tmp_path: Path) -> None:
    path = tmp_path / "data.json"
    path.write_text('[{"a": 1}, {"a": 2}]', encoding="utf-8")
    assert list(JsonSource(path).read()) == [{"a": 1}, {"a": 2}]


def test_csv_rows_use_header_names(tmp_path: Path) -> None:
    path = tmp_path / "data.csv"
    path.write_text("title;primary_category\nDeep Learning;cs.LG\n", encoding="utf-8")
    assert list(CsvSource(path).read()) == [{"title": "Deep Learning", "primary_category": "cs.LG"}]
