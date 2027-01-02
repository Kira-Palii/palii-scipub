# Сховище

SQLite, SQLAlchemy 2, міграції Alembic. Запис: `scipub data/large.jsonl --db data/scipub.db`.

## Таблиця publications

| Стовпець | Тип | Примітка |
|---|---|---|
| id | INTEGER | первинний ключ |
| title | VARCHAR(300) | разом з author — унікальний ключ |
| author | VARCHAR(200) | |
| year | INTEGER, NULL | NULL — рік невідомий («n.d.») |
| category | VARCHAR(100) | індекс `ix_publications_category` |
| created_at | DATETIME | момент запису за UTC |

Запис ідемпотентний: `uq_publications_title_author` разом з `ON CONFLICT DO NOTHING`.
Перший запуск на `large.jsonl` пише 179800 рядків, другий — 0.

## Міграції

| Ревізія | Що робить |
|---|---|
| `cdbc0b9f0fd0` | створює таблицю |
| `3e1ff17dbc72` | додає індекс за категорією |

```
alembic upgrade head      # накотити
alembic downgrade -1      # відкотити один крок
alembic check             # чи збігаються моделі зі схемою
```

Міграції накочують до першого запуску з `--db`. Якщо базу вже створив сам застосунок,
її позначають поточною ревізією: `alembic stamp head`.

## Вимірювання

Таблиці друкує `python scripts/bench_storage.py`. Дослід іде на копії бази.

### Індекс

| Запит | Без індексу, мс | З індексом, мс | План без індексу | План з індексом |
|---|---|---|---|---|
| `SELECT * FROM publications WHERE author = 'Author 17'` | 12.66 | 0.07 | SCAN publications | SEARCH publications USING INDEX ix_bench (author=?) |
| `SELECT * FROM publications WHERE category = 'cs.LG' LIMIT 20` | 0.03 | 0.03 | SCAN publications | SEARCH publications USING INDEX ix_bench (category=?) |
| `SELECT category, count(*) FROM publications GROUP BY category` | 64.57 | 9.99 | SCAN publications | SCAN publications USING COVERING INDEX ix_bench |

- `author` має 4000 різних значень, тому індекс дає найбільший виграш: база йде одразу до
  потрібних рядків (`SEARCH`), а не читає всю таблицю (`SCAN`).
- `category` має п'ять значень, і з `LIMIT 20` потрібні рядки знаходяться одразу й без індексу.
- Для `GROUP BY category` усі дані вже є в індексі (`COVERING INDEX`), таблицю читати не треба.

### Транзакція

| Запис 20000 рядків | Час, с | Рядків за секунду |
|---|---|---|
| коміт після кожного рядка | 260.67 | 77 |
| одна транзакція | 0.05 | 384479 |
| executemany, одна транзакція | 0.03 | 644083 |

Кожен коміт чекає на фізичний запис на диск, тому межа транзакції впливає на час найбільше.
Репозиторій пише пакетами, а коміт робить `session_scope` один раз наприкінці.
