"""Справжнє складання застосунку: жодної підміненої залежності."""

from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from scipub.api import deps

NEW = {"title": "Dev", "author": "Ivanenko", "category": "cs.LG"}


def test_empty_database_is_created(real_client: TestClient, tmp_path: Path) -> None:
    assert real_client.get("/health").json() == {"status": "ok", "publications": 0}
    assert (tmp_path / "real.db").exists()


def test_data_survives_between_requests(real_client: TestClient) -> None:
    """Різні запити — різні сесії, але та сама база."""
    created = real_client.post("/publications", json=NEW).json()
    assert real_client.get(f"/publications/{created['id']}").status_code == 200
    assert real_client.get("/health").json()["publications"] == 1


def test_unreachable_storage_is_503(
    real_client: TestClient, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("DB_PATH", str(tmp_path / "no-such-folder" / "x.db"))
    response = real_client.get("/health")
    assert response.status_code == 503
    assert response.json() == {"detail": "сховище тимчасово недоступне"}


def test_failed_query_is_503_without_details(real_client: TestClient) -> None:
    real_client.get("/health")
    with deps.get_engine().begin() as connection:
        connection.execute(text("DROP TABLE publications"))
    response = real_client.get("/publications")
    assert response.status_code == 503
    assert "no such table" not in response.text
