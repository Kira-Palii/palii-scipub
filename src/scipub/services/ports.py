from collections.abc import Iterable, Iterator
from typing import Any, Protocol

from ..domain.models import Publication


class Source(Protocol):
    """Будь-що, що віддає сирі записи для конвеєра."""

    name: str

    def read(self) -> Iterator[dict[str, Any]]: ...


class PublicationRepository(Protocol):
    """Сховище публікацій: сервіси не знають, яка саме база під ним."""

    def add_many(self, publications: Iterable[Publication]) -> int: ...

    def count(self) -> int: ...

    def by_category(self, category: str) -> list[Publication]: ...

    def top_categories(self, limit: int = 5) -> list[tuple[str, int]]: ...

    def average_year(self) -> float | None: ...
