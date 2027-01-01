"""Порівнює генераторний конвеєр із варіантом на проміжних списках."""

import time
import tracemalloc
from pathlib import Path

from scipub.domain.parsing import to_publication
from scipub.services.pipeline import PipelineStats, collect, deduplicate, parse_all
from scipub.sources.json_file import read_rows_jsonl

PATH = Path("data/large.jsonl")


def lazy() -> int:
    stats = PipelineStats()
    collect(deduplicate(parse_all(read_rows_jsonl(PATH), stats), stats), stats)
    return stats.kept


def greedy() -> int:
    rows = list(read_rows_jsonl(PATH))  # увесь файл у пам'яті
    parsed = [to_publication(row) for row in rows]
    valid = [p for p in parsed if p is not None]
    seen: set[tuple[str, str]] = set()
    unique = []
    for publication in valid:
        if publication.key not in seen:
            seen.add(publication.key)
            unique.append(publication)
    return len(unique)


def main() -> None:
    print("| Підхід | Записів | Час, с | Пік пам'яті, МБ |")
    print("|---|---|---|---|")
    for name, run in (("генераторний конвеєр", lazy), ("проміжні списки", greedy)):
        tracemalloc.start()
        started = time.perf_counter()
        count = run()
        elapsed = time.perf_counter() - started
        peak = tracemalloc.get_traced_memory()[1] / 1024 / 1024
        tracemalloc.stop()
        print(f"| {name} | {count} | {elapsed:.2f} | {peak:.1f} |")


if __name__ == "__main__":
    main()
