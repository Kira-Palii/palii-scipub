"""Композиційний корінь вебчастини: те саме, чим є cli.py для командного рядка."""

from collections.abc import Iterator
from functools import lru_cache
from typing import Annotated

from fastapi import Depends
from sqlalchemy import Engine
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from ..config import Settings, load_settings
from ..errors import StorageError
from ..services.ports import PublicationRepository
from ..storage.db import create_schema, make_engine, make_session_factory
from ..storage.repository import SqlPublicationRepository


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Налаштування читаються один раз на процес."""
    return load_settings()


@lru_cache(maxsize=1)
def get_engine() -> Engine:
    """Двигун бази один на процес: він тримає пул з'єднань."""
    engine = make_engine(get_settings().db_path)
    create_schema(engine)
    return engine


def get_session() -> Iterator[Session]:
    """Сесія живе рівно один запит і закривається після відповіді."""
    session = make_session_factory(get_engine())()
    try:
        yield session
    except SQLAlchemyError as exc:
        raise StorageError("query failed") from exc
    finally:
        session.close()


def get_repository(session: Annotated[Session, Depends(get_session)]) -> PublicationRepository:
    return SqlPublicationRepository(session)


Repo = Annotated[PublicationRepository, Depends(get_repository)]
