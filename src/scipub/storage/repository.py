"""Репозиторій: приймає й віддає доменні об'єкти, SQL лишається всередині."""

from collections.abc import Iterable

from sqlalchemy import ColumnElement, func, select
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..domain.models import Publication
from ..services.read_models import PublicationRecord
from .models import PublicationRow


def _to_row(publication: Publication) -> dict[str, object]:
    return {
        "title": publication.title,
        "author": publication.author,
        "year": publication.year,
        "category": publication.category,
    }


def _to_domain(row: PublicationRow) -> Publication:
    return Publication(title=row.title, author=row.author, year=row.year, category=row.category)


def _to_record(row: PublicationRow) -> PublicationRecord:
    return PublicationRecord(
        id=row.id, title=row.title, author=row.author, year=row.year, category=row.category
    )


def _filters(category: str | None, min_year: int | None) -> list[ColumnElement[bool]]:
    """Умови відбору, спільні для вибірки й підрахунку: інакше total брехатиме."""
    conditions: list[ColumnElement[bool]] = []
    if category is not None:
        conditions.append(PublicationRow.category == category)
    if min_year is not None:
        conditions.append(PublicationRow.year >= min_year)
    return conditions


class SqlPublicationRepository:
    def __init__(self, session: Session, batch_size: int = 500) -> None:
        if batch_size < 1:
            raise ValueError("batch size must be at least 1")
        self._session = session
        self._batch_size = batch_size

    def add_many(self, publications: Iterable[Publication]) -> int:
        """Записує пачками; повторний запуск не створює дублікатів."""
        written = 0
        batch: list[dict[str, object]] = []
        for publication in publications:
            batch.append(_to_row(publication))
            if len(batch) >= self._batch_size:
                written += self._flush(batch)
                batch = []
        if batch:
            written += self._flush(batch)
        return written

    def _flush(self, batch: list[dict[str, object]]) -> int:
        # список параметрів замість .values(batch) — це executemany: SQL будується один раз
        statement = sqlite_insert(PublicationRow).on_conflict_do_nothing(
            index_elements=["title", "author"]
        )
        return self._session.connection().execute(statement, batch).rowcount

    def count(self) -> int:
        return self._session.scalar(select(func.count()).select_from(PublicationRow)) or 0

    def get(self, publication_id: int) -> PublicationRecord | None:
        row = self._session.get(PublicationRow, publication_id)
        return None if row is None else _to_record(row)

    def search(
        self,
        category: str | None = None,
        min_year: int | None = None,
        limit: int = 20,
        offset: int = 0,
    ) -> list[PublicationRecord]:
        rows = self._session.scalars(
            select(PublicationRow)
            .where(*_filters(category, min_year))
            .order_by(PublicationRow.id)  # без сортування сторінки могли б перетинатися
            .limit(limit)
            .offset(offset)
        )
        return [_to_record(row) for row in rows]

    def count_matching(self, category: str | None = None, min_year: int | None = None) -> int:
        statement = (
            select(func.count()).select_from(PublicationRow).where(*_filters(category, min_year))
        )
        return self._session.scalar(statement) or 0

    def add_one(self, publication: Publication) -> PublicationRecord | None:
        """Окрема транзакція на один запис; None, якщо така публікація вже є."""
        row = PublicationRow(**_to_row(publication))
        self._session.add(row)
        try:
            self._session.commit()
        except IntegrityError:
            self._session.rollback()
            return None
        return _to_record(row)

    def by_category(self, category: str) -> list[Publication]:
        """Публікації категорії, новіші спочатку; невідомий рік у кінці."""
        rows = self._session.scalars(
            select(PublicationRow)
            .where(PublicationRow.category == category)
            .order_by(PublicationRow.year.desc().nulls_last(), PublicationRow.id)
        )
        return [_to_domain(row) for row in rows]

    def top_categories(self, limit: int = 5) -> list[tuple[str, int]]:
        rows = self._session.execute(
            select(PublicationRow.category, func.count())
            .group_by(PublicationRow.category)
            .order_by(func.count().desc(), PublicationRow.category)
            .limit(limit)
        )
        return [(category, count) for category, count in rows]

    def average_year(self) -> float | None:
        """Середній рік; рядки з NULL не враховуються."""
        average: float | None = self._session.scalar(select(func.avg(PublicationRow.year)))
        return average
