"""Генерує data/extra.csv: 5000 рядків, із них 500 повторюють large.jsonl і 10 некоректні."""

import csv
import random
from itertools import islice
from pathlib import Path

from scipub.sources.jsonl import JsonlSource

TOTAL = 5000
FIELDS = ["title", "author", "year", "primary_category"]
CATEGORIES = ["cs.LG", "cs.AI", "cs.CL", "quant-ph", "q-bio"]


def main() -> None:
    random.seed(11)
    # рядки 5, 15, 25… у large.jsonl завжди коректні й унікальні
    known = list(islice(JsonlSource(Path("data/large.jsonl")).read(), 5, 5000, 10))
    path = Path("data/extra.csv")
    with path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f, delimiter=";")
        writer.writerow(FIELDS)
        for i in range(TOTAL):
            if i % 10 == 0:
                row = known[i // 10]
                writer.writerow([row["title"], row["author"], row["year"], row["category"]])
                continue
            title = "" if i % 500 == 1 else f"Conference Paper {i}"
            year = random.randint(1995, 2026)
            writer.writerow([title, f"Speaker {i % 700}", year, random.choice(CATEGORIES)])
    print(f"{path}: {TOTAL} рядків")


if __name__ == "__main__":
    main()
