def parse_year(raw: object) -> int | None:
    """Повертає рік числом або None, якщо він невідомий («n.d.», порожній рядок)."""
    if not isinstance(raw, str | int):
        return None
    try:
        return int(raw)
    except ValueError:
        return None
