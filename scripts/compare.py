"""Порівнює генераторний конвеєр із варіантом на проміжних списках."""

import time
import tracemalloc

from pydantic import ValidationError

from scipub.config import load_settings
from scipub.domain.models import Publication
from scipub.services.pipeline import Pipeline
from scipub.services.schemas import PublicationIn
from scipub.sources.jsonl import JsonlSource

PATH = load_settings().data_path


def lazy() -> int:
    return Pipeline([JsonlSource(PATH)]).run().kept


def greedy() -> int:
    rows = list(JsonlSource(PATH).read())  # увесь файл у пам'яті
    valid: list[Publication] = []
    for row in rows:
        try:
            valid.append(PublicationIn.model_validate(row).to_domain())
        except ValidationError:
            continue
    seen: set[tuple[str, str]] = set()
    unique: list[Publication] = []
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
