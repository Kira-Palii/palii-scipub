"""Два досліди для STORAGE.md: вплив індексу й вплив межі транзакції.

Працює з тимчасовою копією data/scipub.db, тому робоча база не змінюється.
Перший запит кожної пари виконується без індексу, другий — з індексом.
"""

import shutil
import sqlite3
import tempfile
import time
from collections.abc import Iterator
from contextlib import closing
from pathlib import Path

DB = Path("data/scipub.db")
ROWS = 20_000
REPEAT = 20
INSERT = "INSERT INTO t (title, author, year) VALUES (?, ?, ?)"


def best_ms(connection: sqlite3.Connection, query: str) -> float:
    times = []
    for _ in range(REPEAT):
        started = time.perf_counter()
        connection.execute(query).fetchall()
        times.append(time.perf_counter() - started)
    return min(times) * 1000


def plan(connection: sqlite3.Connection, query: str) -> str:
    return str(connection.execute(f"EXPLAIN QUERY PLAN {query}").fetchone()[3])


def index_experiment(path: Path) -> None:
    cases = [
        ("author", "SELECT * FROM publications WHERE author = 'Author 17'"),
        ("category", "SELECT * FROM publications WHERE category = 'cs.LG' LIMIT 20"),
        ("category", "SELECT category, count(*) FROM publications GROUP BY category"),
    ]
    print("| Запит | Без індексу, мс | З індексом, мс | План без індексу | План з індексом |")
    print("|---|---|---|---|---|")
    with closing(sqlite3.connect(path)) as db:
        db.execute("DROP INDEX IF EXISTS ix_publications_category")
        for column, query in cases:
            before, plan_before = best_ms(db, query), plan(db, query)
            db.execute(f"CREATE INDEX ix_bench ON publications ({column})")
            after, plan_after = best_ms(db, query), plan(db, query)
            db.execute("DROP INDEX ix_bench")
            print(f"| `{query}` | {before:.2f} | {after:.2f} | {plan_before} | {plan_after} |")


def rows() -> Iterator[tuple[str, str, int]]:
    return ((f"Paper {i}", f"Author {i % 300}", 2000 + i % 27) for i in range(ROWS))


def transaction_experiment(folder: Path) -> None:
    print(f"\n| Запис {ROWS} рядків | Час, с | Рядків за секунду |")
    print("|---|---|---|")
    for name in ("коміт після кожного рядка", "одна транзакція", "executemany, одна транзакція"):
        with closing(sqlite3.connect(folder / "tx.db")) as db:
            db.execute("DROP TABLE IF EXISTS t")
            db.execute("CREATE TABLE t (title TEXT, author TEXT, year INTEGER)")
            started = time.perf_counter()
            if name.startswith("executemany"):
                db.executemany(INSERT, rows())
            else:
                for row in rows():
                    db.execute(INSERT, row)
                    if name.startswith("коміт"):
                        db.commit()
            db.commit()
            elapsed = time.perf_counter() - started
        print(f"| {name} | {elapsed:.2f} | {ROWS / elapsed:.0f} |", flush=True)


def main() -> None:
    if not DB.exists():
        raise SystemExit(f"спершу створи базу: scipub data/large.jsonl --db {DB}")
    with tempfile.TemporaryDirectory() as name:
        folder = Path(name)
        copy = folder / "copy.db"
        shutil.copy(DB, copy)
        index_experiment(copy)
        transaction_experiment(folder)


if __name__ == "__main__":
    main()
