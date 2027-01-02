import logging
from pathlib import Path
from typing import Any

import pytest

from scipub.config import load_settings, mask
from scipub.errors import ConfigError, ParseError, SourceError
from scipub.services.pipeline import Pipeline
from scipub.sources.json_array import JsonSource
from scipub.sources.jsonl import JsonlSource
from tests.conftest import FakeSource


def test_invalid_rows_are_logged_as_warning(
    caplog: pytest.LogCaptureFixture, row: dict[str, Any]
) -> None:
    caplog.set_level(logging.DEBUG)
    Pipeline([FakeSource([row, {"title": "", "author": "B"}])]).run()
    assert "skipped 1 invalid rows" in caplog.text
    assert "skip row: 1 validation errors" in caplog.text


def test_clean_run_has_no_warnings(caplog: pytest.LogCaptureFixture, row: dict[str, Any]) -> None:
    caplog.set_level(logging.DEBUG)
    Pipeline([FakeSource([row])]).run()
    assert all(record.levelno < logging.WARNING for record in caplog.records)


def test_missing_file_raises_source_error(tmp_path: Path) -> None:
    with pytest.raises(SourceError, match="cannot open"):
        list(JsonlSource(tmp_path / "no-such.jsonl").read())


def test_source_error_keeps_original_cause(tmp_path: Path) -> None:
    with pytest.raises(SourceError) as exc:
        list(JsonlSource(tmp_path / "no-such.jsonl").read())
    assert isinstance(exc.value.__cause__, FileNotFoundError)


def test_broken_json_array_raises_parse_error(tmp_path: Path) -> None:
    path = tmp_path / "broken.json"
    path.write_text("[{", encoding="utf-8")
    with pytest.raises(ParseError, match="not valid JSON"):
        list(JsonSource(path).read())


def test_invalid_log_level_is_config_error(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("LOG_LEVEL", "LOUD")
    with pytest.raises(ConfigError, match="LOG_LEVEL"):
        load_settings()


def test_secret_is_masked() -> None:
    assert mask("super-secret-token-4417") == "*******************4417"
    assert mask("abc") == "****"
