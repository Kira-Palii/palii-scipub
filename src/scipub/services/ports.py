from collections.abc import Iterable, Iterator
from typing import Any, Protocol

from ..domain.models import Publication
from .read_models import PublicationRecord


class Source(Protocol):
    """Будь-що, що віддає сирі записи для конвеєра."""

    name: str

    def read(self) -> Iterator[dict[str, Any]]: ...


class PublicationSink(Protocol):
    """Будь-що, куди можна скласти публікації. Більшого конвеєру не треба."""

    def add_many(self, publications: Iterable[Publication]) -> int: ...


class PublicationRepository(PublicationSink, Protocol):
    """Повне сховище: запис плюс усі запити, потрібні API."""

    def count(self) -> int: ...

    def get(self, publication_id: int) -> PublicationRecord | None: ...

    def search(
        self,
        category: str | None = None,
        min_year: int | None = None,
        limit: int = 20,
        offset: int = 0,
    ) -> list[PublicationRecord]: ...

    def count_matching(self, category: str | None = None, min_year: int | None = None) -> int: ...

    def add_one(self, publication: Publication) -> PublicationRecord | None: ...

    def top_categories(self, limit: int = 5) -> list[tuple[str, int]]: ...
