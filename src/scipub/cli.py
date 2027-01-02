"""Композиційний корінь: лише тут відомо, які саме джерела існують."""

import argparse
import logging
import time
import tracemalloc
from collections.abc import Callable
from contextlib import ExitStack
from itertools import islice
from pathlib import Path

from .config import Settings, load_settings, mask
from .errors import SciPubError, SourceError
from .logging_setup import setup
from .services.pipeline import Pipeline, PipelineStats, batched
from .services.ports import Source
from .sources.api import ApiSource, make_client
from .sources.async_api import AsyncApiSource
from .sources.async_client import make_async_client
from .sources.csv_file import CsvSource
from .sources.json_array import JsonSource
from .sources.jsonl import JsonlSource
from .storage.db import create_schema, make_engine, make_session_factory, session_scope
from .storage.repository import SqlPublicationRepository

logger = logging.getLogger(__name__)

FACTORIES: dict[str, Callable[[Path], Source]] = {
    ".json": JsonSource,
    ".jsonl": JsonlSource,
    ".csv": CsvSource,  # єдина зміна поза sources/
}


def positive_int(raw: str) -> int:
    value = int(raw)
    if value < 1:
        raise argparse.ArgumentTypeError("має бути не менше 1")
    return value


def build_source(path: Path) -> Source:
    try:
        factory = FACTORIES[path.suffix]
    except KeyError:
        raise SourceError(f"unsupported file type: {path.suffix}") from None
    return factory(path)


def build_sources(
    args: argparse.Namespace, settings: Settings, resources: ExitStack
) -> list[Source]:
    sources = [build_source(path) for path in args.paths]
    base_url = args.api_url or settings.api_base_url
    if base_url:
        token = mask(settings.api_token) if settings.api_token else "not set"
        logger.info("API source: %s (token %s)", base_url, token)
        if args.async_api:
            async_client = make_async_client(base_url, settings.api_token, args.concurrency)
            sources.append(AsyncApiSource(async_client, concurrency=args.concurrency))
        else:
            client = resources.enter_context(make_client(base_url, settings.api_token))
            sources.append(ApiSource(client))
    if not sources:
        raise SourceError("no source given: pass a file or --api-url")
    return sources


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="scipub")
    parser.add_argument("paths", nargs="*", type=Path, help="файли з даними")
    parser.add_argument("--api-url", metavar="URL", help="читати також із HTTP-API")
    parser.add_argument("--async-api", action="store_true", help="читати сторінки API паралельно")
    parser.add_argument(
        "--concurrency",
        type=positive_int,
        default=10,
        metavar="N",
        help="скільки запитів виконувати одночасно з --async-api",
    )
    parser.add_argument("--stats", action="store_true", help="роки, час і пік пам'яті")
    parser.add_argument("--preview", type=int, metavar="N", help="показати перші N записів")
    parser.add_argument("--db", type=Path, metavar="PATH", help="записати результат у базу SQLite")
    parser.add_argument(
        "--batch-size",
        type=int,
        metavar="N",
        help="розмір пакета для запису з --db; без --db лише рахує пакети",
    )
    parser.add_argument(
        "--log-level",
        choices=["DEBUG", "INFO", "WARNING", "ERROR"],
        help="перекриває значення з .env і змінних середовища",
    )
    return parser


def print_summary(stats: PipelineStats) -> None:
    print(f"Прочитано записів:   {stats.read}")
    print(f"Відхилено:           {stats.invalid}")
    print(f"Дублікатів:          {stats.duplicates}")
    print(f"Залишилось:          {stats.kept}")
    if stats.stored is not None:
        print(f"Записано в базу:     {stats.stored}")
    for name, count in stats.by_source.items():
        print(f"  з {name}: {count}")
    for category, count in stats.by_category.most_common():
        print(f"  {category}: {count}")


def print_years(stats: PipelineStats) -> None:
    if stats.year_avg is not None:
        print(f"Рік: min={stats.year_min} max={stats.year_max} avg={stats.year_avg:.1f}")


def run_with_storage(pipeline: Pipeline, db_path: Path, batch_size: int) -> PipelineStats:
    """Створює схему, якщо її немає, і пише потік публікацій у базу."""
    engine = make_engine(db_path)
    try:
        create_schema(engine)
        with session_scope(make_session_factory(engine)) as session:
            return pipeline.run_into(SqlPublicationRepository(session, batch_size))
    finally:
        engine.dispose()


def run(pipeline: Pipeline, args: argparse.Namespace, settings: Settings) -> None:
    if args.preview:
        stats = PipelineStats()
        for publication in islice(pipeline.stream(stats), args.preview):
            print(publication)
        print(f"прочитано рядків: {stats.read}")
        return

    if args.batch_size and not args.db:
        batches = batched(pipeline.stream(PipelineStats()), args.batch_size)
        print(f"Пакетів по {args.batch_size}: {sum(1 for _ in batches)}")
        return

    if args.stats:
        tracemalloc.start()
    started = time.perf_counter()
    if args.db:
        stats = run_with_storage(pipeline, args.db, args.batch_size or settings.batch_size)
    else:
        stats = pipeline.run()
    elapsed = time.perf_counter() - started
    print_summary(stats)

    if args.stats:
        peak = tracemalloc.get_traced_memory()[1] / 1024 / 1024
        tracemalloc.stop()
        print_years(stats)
        print(f"Час: {elapsed:.2f} с, пік пам'яті: {peak:.1f} МБ")


def main(argv: list[str] | None = None) -> None:
    args = build_parser().parse_args(argv)
    try:
        settings = load_settings()
        setup(args.log_level or settings.log_level)
        with ExitStack() as resources:  # закриває HTTP-клієнт, навіть якщо сталася помилка
            run(Pipeline(build_sources(args, settings, resources)), args, settings)
    except SciPubError as exc:
        logger.error("%s", exc)
        raise SystemExit(1) from exc


if __name__ == "__main__":
    main()
