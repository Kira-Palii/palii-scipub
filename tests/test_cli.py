from pathlib import Path

import httpx
import pytest

from scipub.cli import main


def test_summary_is_printed(
    jsonl_file: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr("sys.argv", ["scipub", str(jsonl_file)])
    main()
    out = capsys.readouterr().out
    assert "Прочитано записів:   4" in out
    assert "Залишилось:          2" in out


def test_stats_show_years_and_memory(jsonl_file: Path, capsys: pytest.CaptureFixture[str]) -> None:
    main([str(jsonl_file), "--stats"])
    out = capsys.readouterr().out
    assert "Рік: min=2024 max=2024 avg=2024.0" in out
    assert "пік пам'яті" in out


def test_preview_stops_early(jsonl_file: Path, capsys: pytest.CaptureFixture[str]) -> None:
    main([str(jsonl_file), "--preview", "1"])
    assert "прочитано рядків: 1" in capsys.readouterr().out


def test_batches_are_counted(jsonl_file: Path, capsys: pytest.CaptureFixture[str]) -> None:
    main([str(jsonl_file), "--batch-size", "1"])
    assert "Пакетів по 1: 2" in capsys.readouterr().out


def test_second_run_writes_nothing(
    jsonl_file: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    args = [str(jsonl_file), "--db", str(tmp_path / "scipub.db")]
    main(args)
    assert "Записано в базу:     2" in capsys.readouterr().out
    main(args)
    assert "Записано в базу:     0" in capsys.readouterr().out


@pytest.mark.parametrize("name", ["no-such.jsonl", "data.xml"])
def test_bad_source_exits_with_code_1(tmp_path: Path, name: str) -> None:
    with pytest.raises(SystemExit) as exc:
        main([str(tmp_path / name)])
    assert exc.value.code == 1


def test_invalid_settings_exit_with_code_1(
    jsonl_file: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("LOG_LEVEL", "LOUD")
    with pytest.raises(SystemExit) as exc:
        main([str(jsonl_file)])
    assert exc.value.code == 1


def test_flag_beats_environment(jsonl_file: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Пріоритет: аргумент командного рядка > змінна середовища > .env."""
    levels: list[str] = []
    monkeypatch.setattr("scipub.cli.setup", levels.append)
    monkeypatch.setenv("LOG_LEVEL", "ERROR")
    main([str(jsonl_file), "--log-level", "DEBUG"])
    assert levels == ["DEBUG"]


def test_environment_beats_dotenv(
    jsonl_file: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    levels: list[str] = []
    monkeypatch.setattr("scipub.cli.setup", levels.append)
    (tmp_path / ".env").write_text("LOG_LEVEL=ERROR\n", encoding="utf-8")
    main([str(jsonl_file)])
    monkeypatch.setenv("LOG_LEVEL", "WARNING")
    main([str(jsonl_file)])
    assert levels == ["ERROR", "WARNING"]


def fake_client(base_url: str, token: str = "") -> httpx.Client:
    """Клієнт без мережі: одна сторінка з одним записом, далі порожньо."""

    def handler(request: httpx.Request) -> httpx.Response:
        first = request.url.params["page"] == "1"
        return httpx.Response(200, json=[{"title": "From API", "author": "A"}] if first else [])

    return httpx.Client(transport=httpx.MockTransport(handler), base_url=base_url)


def test_file_and_api_are_read_together(
    jsonl_file: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr("scipub.cli.make_client", fake_client)
    main([str(jsonl_file), "--api-url", "http://api.test"])
    out = capsys.readouterr().out
    assert "з jsonl: 2" in out
    assert "з api: 1" in out


def test_token_is_masked_in_log(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    monkeypatch.setattr("scipub.cli.make_client", fake_client)
    monkeypatch.setenv("API_TOKEN", "super-secret-token-4417")
    caplog.set_level("INFO")
    main(["--api-url", "http://api.test"])
    assert "super-secret" not in caplog.text
    assert "***4417" in caplog.text


def test_no_source_exits_with_code_1() -> None:
    with pytest.raises(SystemExit) as exc:
        main([])
    assert exc.value.code == 1


def test_async_api_gives_same_result(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    limits: list[int] = []

    def fake_async_client(base_url: str, token: str, concurrency: int) -> httpx.AsyncClient:
        limits.append(concurrency)
        body = {"items": [{"title": "From API", "author": "A"}], "total": 1}
        transport = httpx.MockTransport(lambda _: httpx.Response(200, json=body))
        return httpx.AsyncClient(transport=transport, base_url=base_url)

    monkeypatch.setattr("scipub.cli.make_async_client", fake_async_client)
    main(["--api-url", "http://api.test", "--async-api", "--concurrency", "3"])
    assert "Залишилось:          1" in capsys.readouterr().out
    assert limits == [3]


@pytest.mark.parametrize("value", ["0", "-1", "many"])
def test_invalid_concurrency_is_rejected(value: str) -> None:
    with pytest.raises(SystemExit) as exc:
        main(["--api-url", "http://api.test", "--async-api", "--concurrency", value])
    assert exc.value.code == 2
