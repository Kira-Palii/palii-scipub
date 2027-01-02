"""Підключення до бази й межа транзакції."""

from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any

from sqlalchemy import Engine, create_engine, event
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session, sessionmaker

from ..errors import SciPubError, StorageError
from .models import Base


def make_engine(path: Path, echo: bool = False) -> Engine:
    # вебсервер обробляє запити в різних потоках; безпеку дає окрема сесія на запит
    engine = create_engine(
        f"sqlite:///{path}", echo=echo, connect_args={"check_same_thread": False}
    )

    @event.listens_for(engine, "connect")
    def _enable_foreign_keys(connection: Any, _record: Any) -> None:
        connection.execute("PRAGMA foreign_keys=ON")  # SQLite за замовчуванням їх ігнорує

    return engine


def create_schema(engine: Engine) -> None:
    """Створює таблиці, яких ще немає; наявні не змінює."""
    try:
        Base.metadata.create_all(engine)
    except SQLAlchemyError as exc:
        raise StorageError(f"cannot open database {engine.url.database}") from exc


def make_session_factory(engine: Engine) -> sessionmaker[Session]:
    return sessionmaker(bind=engine)


@contextmanager
def session_scope(factory: sessionmaker[Session]) -> Iterator[Session]:
    """Одна транзакція: коміт на виході, відкат на будь-якій помилці."""
    session = factory()
    try:
        yield session
        session.commit()
    except SciPubError:
        session.rollback()
        raise  # своя помилка вже має зрозуміле повідомлення
    except Exception as exc:
        session.rollback()
        raise StorageError("transaction failed") from exc
    finally:
        session.close()
