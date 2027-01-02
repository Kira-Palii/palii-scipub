"""Композиційний корінь: лише тут відомо, які саме джерела існують."""

import argparse
import logging
import time
import tracemalloc
from collections.abc import Callable
from itertools import islice
from pathlib import Path

from .config import load_settings
from .errors import SciPubError, SourceError
from .logging_setup import setup
from .services.pipeline import Pipeline, PipelineStats, batched
from .services.ports import Source
from .sources.csv_file import CsvSource
from .sources.json_array import JsonSource
from .sources.jsonl import JsonlSource

logger = logging.getLogger(__name__)

FACTORIES: dict[str, Callable[[Path], Source]] = {
    ".json": JsonSource,
    ".jsonl": JsonlSource,
    ".csv": CsvSource,  # єдина зміна поза sources/
}


def build_source(path: Path) -> Source:
    try:
        factory = FACTORIES[path.suffix]
    except KeyError:
        raise SourceError(f"unsupported file type: {path.suffix}") from None
    return factory(path)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="scipub")
    parser.add_argument("paths", nargs="+", type=Path, help="файли з даними")
    parser.add_argument("--stats", action="store_true", help="роки, час і пік пам'яті")
    parser.add_argument("--preview", type=int, metavar="N", help="показати перші N записів")
    parser.add_argument("--batch-size", type=int, metavar="N", help="порахувати пакети по N")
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
    for name, count in stats.by_source.items():
        print(f"  з {name}: {count}")
    for category, count in stats.by_category.most_common():
        print(f"  {category}: {count}")


def print_years(stats: PipelineStats) -> None:
    if stats.year_avg is not None:
        print(f"Рік: min={stats.year_min} max={stats.year_max} avg={stats.year_avg:.1f}")


def run(args: argparse.Namespace) -> None:
    pipeline = Pipeline([build_source(path) for path in args.paths])

    if args.preview:
        stats = PipelineStats()
        for publication in islice(pipeline.stream(stats), args.preview):
            print(publication)
        print(f"прочитано рядків: {stats.read}")
        return

    if args.batch_size:
        batches = batched(pipeline.stream(PipelineStats()), args.batch_size)
        print(f"Пакетів по {args.batch_size}: {sum(1 for _ in batches)}")
        return

    if args.stats:
        tracemalloc.start()
    started = time.perf_counter()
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
        run(args)
    except SciPubError as exc:
        logger.error("%s", exc)
        raise SystemExit(1) from exc


if __name__ == "__main__":
    main()
