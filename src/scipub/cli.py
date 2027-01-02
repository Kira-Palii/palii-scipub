import argparse
import time
import tracemalloc
from itertools import islice
from pathlib import Path

from .config import Settings
from .services.pipeline import PipelineStats, batched, collect, deduplicate, parse_all
from .sources.json_file import read_rows, read_rows_jsonl

READERS = {".json": read_rows, ".jsonl": read_rows_jsonl}


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="scipub")
    parser.add_argument("path", nargs="?", type=Path, help="файл .json або .jsonl")
    parser.add_argument("--stats", action="store_true", help="роки, час і пік пам'яті")
    parser.add_argument("--preview", type=int, metavar="N", help="показати перші N записів")
    parser.add_argument("--batch-size", type=int, metavar="N", help="порахувати пакети по N")
    return parser


def print_summary(stats: PipelineStats) -> None:
    print(f"Прочитано записів:   {stats.read}")
    print(f"Відхилено:           {stats.invalid}")
    print(f"Дублікатів:          {stats.duplicates}")
    print(f"Залишилось:          {stats.kept}")
    for category, count in stats.by_category.most_common():
        print(f"  {category}: {count}")


def main(argv: list[str] | None = None) -> None:
    parser = build_parser()
    args = parser.parse_args(argv)
    path: Path = args.path or Settings().data_path
    if path.suffix not in READERS:
        parser.error(f"непідтримуваний формат: {path.suffix}")

    stats = PipelineStats()
    rows = READERS[path.suffix](path)
    pipeline = deduplicate(parse_all(rows, stats), stats)

    if args.preview:
        for publication in islice(pipeline, args.preview):
            print(publication)
        print(f"прочитано рядків: {stats.read}")
        return

    if args.batch_size:
        count = sum(1 for _ in batched(pipeline, args.batch_size))
        print(f"Пакетів по {args.batch_size}: {count}")
        return

    if args.stats:
        tracemalloc.start()
    started = time.perf_counter()
    collect(pipeline, stats)
    elapsed = time.perf_counter() - started
    print_summary(stats)

    if args.stats:
        peak = tracemalloc.get_traced_memory()[1] / 1024 / 1024
        tracemalloc.stop()
        if stats.year_avg is not None:
            print(f"Рік: min={stats.year_min} max={stats.year_max} avg={stats.year_avg:.1f}")
        print(f"Час: {elapsed:.2f} с, пік пам'яті: {peak:.1f} МБ")


if __name__ == "__main__":
    main()
