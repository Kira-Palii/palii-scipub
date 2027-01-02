# Типізація

| Перевірка | Команда | Помилок |
|---|---|---|
| базова лінія, код після ПР4 | `mypy --strict src tests` | 21 у 6 файлах |
| базова лінія, лише код застосунку | `mypy --strict src` | 5 у 3 файлах |
| після ПР5 | `mypy src tests` (strict у `pyproject.toml`) | 0 у 20 файлах |

Найчастіші помилки базової лінії: `no-untyped-def` (тести без `-> None`), `type-arg`
(`dict` і `Counter` без параметрів типу), `arg-type` (`batched` приймала лише публікації,
тепер вона узагальнена: `batched[T]`).

## Де лишився Any

- `sources/json_file.py`: `json.load` і `json.loads` повертають дані невідомої структури.
- `services/pipeline.py`, параметр `rows` у `parse_all`: сирі записи до валідації.

Після `PublicationIn.model_validate(row).to_domain()` по коду ходить лише типізована `Publication`.

## Заглушені помилки

Одна, у тесті: `publication.year = 2025  # type: ignore[misc]`. Тест навмисно порушує
незмінність моделі, щоб перевірити заборону.
