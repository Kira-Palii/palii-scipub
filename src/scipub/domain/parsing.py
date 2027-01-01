from .models import Publication
from .text import normalize_title


def parse_year(raw: object) -> int | None:
    if not isinstance(raw, str | int):
        return None
    try:
        return int(raw)
    except ValueError:
        return None


def to_publication(row: dict) -> Publication | None:
    title = normalize_title(row.get("title") or "")
    if not title:
        return None
    return Publication(
        title=title,
        author=row.get("author", ""),
        year=parse_year(row.get("year")),
        category=row.get("category", ""),
    )
