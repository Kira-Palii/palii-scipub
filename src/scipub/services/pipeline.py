import logging
from collections import Counter
from collections.abc import Iterable, Iterator
from dataclasses import dataclass, field
from itertools import islice
from typing import Any

from pydantic import ValidationError

from ..domain.models import Publication
from .ports import PublicationRepository, Source
from .schemas import PublicationIn

logger = logging.getLogger(__name__)


@dataclass(slots=True)
class PipelineStats:
    """Лічильники, які наповнюють етапи конвеєра."""

    read: int = 0
    invalid: int = 0
    duplicates: int = 0
    kept: int = 0
    stored: int | None = None  # None, якщо запуск без бази
    by_source: Counter[str] = field(default_factory=Counter)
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
        except ValidationError as exc:
            stats.invalid += 1
            logger.debug("skip row: %d validation errors", exc.error_count())


def deduplicate(
    items: Iterable[Publication],
    stats: PipelineStats,
    seen: set[tuple[str, str]] | None = None,
) -> Iterator[Publication]:
    """Пропускає повтори; спільна множина seen шукає їх між кількома джерелами."""
    seen = set() if seen is None else seen
    for publication in items:
        if publication.key in seen:
            stats.duplicates += 1
            continue
        seen.add(publication.key)
        yield publication


def observe(items: Iterable[Publication], stats: PipelineStats) -> Iterator[Publication]:
    """Рахує агрегати за один прохід і пропускає записи далі."""
    for publication in items:
        stats.kept += 1
        stats.by_category[publication.category] += 1
        year = publication.year
        if year is not None:
            stats.year_count += 1
            stats.year_sum += year
            if stats.year_min is None or year < stats.year_min:
                stats.year_min = year
            if stats.year_max is None or year > stats.year_max:
                stats.year_max = year
        yield publication


def collect(items: Iterable[Publication], stats: PipelineStats) -> None:
    """Споживає потік; самі записи в пам'яті не лишаються."""
    for _ in observe(items, stats):
        pass


def batched[T](items: Iterable[T], size: int) -> Iterator[tuple[T, ...]]:
    if size < 1:
        raise ValueError("batch size must be at least 1")
    iterator = iter(items)
    while batch := tuple(islice(iterator, size)):
        yield batch


class Pipeline:
    """Сценарій обробки: знає лише протокол Source, а не конкретні файли."""

    def __init__(self, sources: list[Source]) -> None:
        self._sources = sources

    def stream(self, stats: PipelineStats) -> Iterator[Publication]:
        """Ледачий потік унікальних публікацій з усіх джерел."""
        seen: set[tuple[str, str]] = set()
        for source in self._sources:
            for publication in deduplicate(parse_all(source.read(), stats), stats, seen):
                stats.by_source[source.name] += 1
                yield publication

    def run(self) -> PipelineStats:
        stats = PipelineStats()
        self._log_start()
        collect(self.stream(stats), stats)
        self._log_done(stats)
        return stats

    def run_into(self, repository: PublicationRepository) -> PipelineStats:
        """Веде потік одразу у сховище, не збираючи його в пам'яті."""
        stats = PipelineStats()
        self._log_start()
        stats.stored = repository.add_many(observe(self.stream(stats), stats))
        self._log_done(stats)
        return stats

    def _log_start(self) -> None:
        logger.info("start processing %d source(s)", len(self._sources))

    @staticmethod
    def _log_done(stats: PipelineStats) -> None:
        logger.info(
            "done: kept %d, invalid %d, duplicates %d",
            stats.kept,
            stats.invalid,
            stats.duplicates,
        )
        if stats.invalid:
            logger.warning("skipped %d invalid rows", stats.invalid)
