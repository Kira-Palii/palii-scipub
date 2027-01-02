# REST API

```
uvicorn scipub.api.app:app --reload
```

Опис контракту: `http://127.0.0.1:8000/docs` і `/openapi.json`. База береться з `DB_PATH`
(за замовчуванням `data/scipub.db`).

## Контракт

| Операція | Успіх | Помилки |
|---|---|---|
| `GET /health` | 200 | 503 |
| `GET /publications?category=&min_year=&limit=&offset=` | 200 | 422, 503 |
| `GET /publications/{id}` | 200 | 404, 422, 503 |
| `POST /publications` | 201 | 409, 422, 503 |
| `GET /stats/categories?limit=` | 200 | 422, 503 |

- 409 — публікація з такою самою парою «назва + автор» уже є. Назва порівнюється після
  нормалізації, тому `LEAD python METHODS` і `lead python methods` — одна публікація.
- 422 — параметр або тіло не пройшли перевірку; поле `loc` показує, де саме помилка.
- 503 — сховище недоступне або запит до бази не виконався. Подробиці йдуть лише в журнал.
- `limit` — від 1 до 100. `total` рахується за тими самими фільтрами, що й сторінка.

## Приклади

`GET /publications?category=q-bio&min_year=2024&limit=1`

```json
{"items":[{"id":20,"title":"quantum computing 22","author":"Author 22","year":2024,"category":"q-bio"}],"total":2892,"limit":1,"offset":0}
```

`GET /publications/999999`, код 404

```json
{"detail":"публікації 999999 не існує"}
```

`POST /publications` з тілом `{"title":"  Lead   PYTHON Methods ","author":"Nova"}`, код 201

```json
{"id":179801,"title":"lead python methods","author":"Nova","year":null,"category":""}
```

## Вимірювання

| Запит | Розмір, байт | Найкращий час, мс |
|---|---|---|
| `GET /publications?limit=20` | 1875 | 6.4 |
| `GET /publications?limit=100` | 9299 | 8.1 |

Сторінка зі 100 записів важить приблизно вп'ятеро більше, ніж із 20: розмір відповіді
пропорційний `limit`. Тому верхня межа захищає сервіс від запиту «віддай усе».
