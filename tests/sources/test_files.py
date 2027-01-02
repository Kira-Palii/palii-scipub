import logging
from collections.abc import Callable
from pathlib import Path

import pytest

from scipub.errors import ParseError, SourceError
from scipub.services.ports import Source
from scipub.sources.csv_file import CsvSource
from scipub.sources.json_array import JsonSource
from scipub.sources.jsonl import JsonlSource


def test_malformed_line_is_skipped_and_logged(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    path = tmp_path / "broken.jsonl"
    path.write_text('{"a": 1}\n{not json}\n\n{"a": 2}\n', encoding="utf-8")
    caplog.set_level(logging.DEBUG, logger="scipub.sources.jsonl")

    assert list(JsonlSource(path).read()) == [{"a": 1}, {"a": 2}]
    assert "skip malformed line 2" in caplog.text


def test_json_array_is_read(tmp_path: Path) -> None:
    path = tmp_path / "data.json"
    path.write_text('[{"a": 1}, {"a": 2}]', encoding="utf-8")
    assert list(JsonSource(path).read()) == [{"a": 1}, {"a": 2}]


def test_json_object_instead_of_array_is_rejected(tmp_path: Path) -> None:
    path = tmp_path / "object.json"
    path.write_text('{"a": 1}', encoding="utf-8")
    with pytest.raises(ParseError, match="must contain a JSON array"):
        list(JsonSource(path).read())


def test_csv_rows_use_header_names(tmp_path: Path) -> None:
    path = tmp_path / "data.csv"
    path.write_text("title;primary_category\nDeep Learning;cs.LG\n", encoding="utf-8")
    assert list(CsvSource(path).read()) == [{"title": "Deep Learning", "primary_category": "cs.LG"}]


@pytest.mark.parametrize("factory", [JsonlSource, JsonSource, CsvSource])
def test_missing_file_raises_source_error(
    tmp_path: Path, factory: Callable[[Path], Source]
) -> None:
    with pytest.raises(SourceError, match="cannot open"):
        list(factory(tmp_path / "no-such-file").read())
