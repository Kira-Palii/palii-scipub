from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from scipub.api import deps
from scipub.api.app import create_app
from scipub.domain.models import Publication
from scipub.storage.db import create_schema, make_engine, make_session_factory
from scipub.storage.repository import SqlPublicationRepository


@pytest.fixture
def session(tmp_path: Path) -> Iterator[Session]:
    engine = make_engine(tmp_path / "test.db")
    create_schema(engine)
    with make_session_factory(engine)() as db:
        yield db
    engine.dispose()


@pytest.fixture
def client(session: Session) -> Iterator[TestClient]:
    """Застосунок, у якому справжню сесію підмінено тестовою."""
    app = create_app()
    app.dependency_overrides[deps.get_session] = lambda: session
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture
def filled(client: TestClient, session: Session) -> TestClient:
    """Той самий клієнт, але в базі п'ять публікацій: ідентифікатори 1–5."""
    SqlPublicationRepository(session).add_many(
        [
            Publication("deep learning", "Ivanenko", 2024, "cs.LG"),
            Publication("graph networks", "Petrenko", 2019, "cs.LG"),
            Publication("federated learning", "Moroz", None, "cs.LG"),
            Publication("qubits", "Bondar", 2022, "quant-ph"),
            Publication("protein folding", "Lysenko", 2023, "q-bio"),
        ]
    )
    session.commit()
    return client


@pytest.fixture
def real_client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[TestClient]:
    """Застосунок без підмін: справжні налаштування, двигун і сесії."""
    monkeypatch.setenv("DB_PATH", str(tmp_path / "real.db"))
    deps.get_settings.cache_clear()
    deps.get_engine.cache_clear()
    with TestClient(create_app()) as test_client:
        yield test_client
    if deps.get_engine.cache_info().currsize:
        deps.get_engine().dispose()
    deps.get_engine.cache_clear()
    deps.get_settings.cache_clear()
