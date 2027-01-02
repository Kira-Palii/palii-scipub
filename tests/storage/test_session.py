from pathlib import Path

import pytest
from sqlalchemy.orm import Session, sessionmaker

from scipub.domain.models import Publication
from scipub.errors import SourceError, StorageError
from scipub.storage.db import create_schema, make_engine, session_scope
from scipub.storage.repository import SqlPublicationRepository

PAPER = Publication("deep learning", "Ivanenko", 2024, "cs.LG")


def test_successful_transaction_is_committed(factory: sessionmaker[Session]) -> None:
    with session_scope(factory) as session:
        SqlPublicationRepository(session).add_many([PAPER])
    with session_scope(factory) as session:
        assert SqlPublicationRepository(session).count() == 1


def test_failed_transaction_rolls_everything_back(factory: sessionmaker[Session]) -> None:
    """Помилка в середині транзакції не має лишити половину записів."""
    with (
        pytest.raises(StorageError, match="transaction failed") as exc,
        session_scope(factory) as session,
    ):
        SqlPublicationRepository(session).add_many([PAPER])
        raise RuntimeError("щось пішло не так уже після запису")
    assert isinstance(exc.value.__cause__, RuntimeError)
    with session_scope(factory) as session:
        assert SqlPublicationRepository(session).count() == 0


def test_own_error_keeps_its_message(factory: sessionmaker[Session]) -> None:
    with pytest.raises(SourceError, match="cannot open"), session_scope(factory):
        raise SourceError("cannot open file")


def test_unreachable_database_is_storage_error(tmp_path: Path) -> None:
    engine = make_engine(tmp_path / "no-such-folder" / "test.db")
    with pytest.raises(StorageError, match="cannot open database"):
        create_schema(engine)
    engine.dispose()
