from collections import Counter
from collections.abc import Iterable, Iterator
from dataclasses import dataclass, field
from itertools import islice
from pathlib import Path
from typing import Any

from pydantic import ValidationError

from ..domain.models import Publication
from ..sources.json_file import read_rows
from ..sources.schemas import PublicationIn


@dataclass(slots=True)
class PipelineStats:
    """Лічильники, які наповнюють етапи конвеєра."""

    read: int = 0
    invalid: int = 0
    duplicates: int = 0
    kept: int = 0
    by_category: Counter[str] = field(default_factory=Counter)
    year_count: int = 0
    year_sum: int = 0
    year_min: int | None = None
    year_max: int | None = None

    @property
    def year_avg(self) -> float | None:
        if not self.year_count:
            return None
        return self.year_sum / self.year_count


def parse_all(rows: Iterable[dict[str, Any]], stats: PipelineStats) -> Iterator[Publication]:
    for row in rows:
        stats.read += 1
        try:
            yield PublicationIn.model_validate(row).to_domain()
        except ValidationError:
            stats.invalid += 1


def deduplicate(items: Iterable[Publication], stats: PipelineStats) -> Iterator[Publication]:
    seen: set[tuple[str, str]] = set()
    for publication in items:
        if publication.key in seen:
            stats.duplicates += 1
            continue
        seen.add(publication.key)
        yield publication


def collect(items: Iterable[Publication], stats: PipelineStats) -> None:
    """Споживає потік за один прохід; самі записи в пам'яті не лишаються."""
    for publication in items:
        stats.kept += 1
        stats.by_category[publication.category] += 1
        year = publication.year
        if year is None:
            continue
        stats.year_count += 1
        stats.year_sum += year
        if stats.year_min is None or year < stats.year_min:
            stats.year_min = year
        if stats.year_max is None or year > stats.year_max:
            stats.year_max = year


def batched[T](items: Iterable[T], size: int) -> Iterator[tuple[T, ...]]:
    if size < 1:
        raise ValueError("batch size must be at least 1")
    iterator = iter(items)
    while batch := tuple(islice(iterator, size)):
        yield batch


def load_publications(path: Path) -> list[Publication]:
    """Невеликий JSON-масив цілком: список свідомо матеріалізується."""
    stats = PipelineStats()
    return list(deduplicate(parse_all(read_rows(path), stats), stats))
