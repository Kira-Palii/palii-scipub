"""Генерує data/large.jsonl: 200 000 записів із дублікатами, порожніми назвами й невідомим роком."""

import json
import random
from pathlib import Path

TOTAL = 200_000
TOPICS = [
    "Deep Learning",
    "Graph Neural Networks",
    "Quantum Computing",
    "Protein Folding",
    "Language Models",
]
CATEGORIES = ["cs.LG", "cs.AI", "cs.CL", "quant-ph", "q-bio"]


def main() -> None:
    random.seed(7)
    path = Path("data/large.jsonl")
    path.parent.mkdir(exist_ok=True)

    prev: dict[str, str] | None = None
    with path.open("w", encoding="utf-8") as f:
        for i in range(TOTAL):
            if i % 10 == 3 and prev is not None:
                row = dict(prev)  # дублікат публікації
            else:
                row = {
                    "title": f"{random.choice(TOPICS)} {i}",
                    "author": f"Author {i % 4000}",
                    "year": str(random.randint(1995, 2026)) if i % 7 else "n.d.",
                    "category": random.choice(CATEGORIES),
                }
            if i % 1000 == 0:
                row = dict(row, title="")  # некоректний запис
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
            prev = row
    print(f"{path}: {TOTAL} записів")


if __name__ == "__main__":
    main()
