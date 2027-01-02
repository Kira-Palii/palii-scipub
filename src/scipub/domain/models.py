from dataclasses import dataclass

MIN_YEAR = 1500
MAX_YEAR = 2100
RECENT_SINCE = 2023


@dataclass(frozen=True, slots=True)
class Publication:
    """Наукова публікація. Якщо об'єкт існує, він коректний."""

    title: str
    author: str
    year: int | None
    category: str

    def __post_init__(self) -> None:
        if not self.title.strip():
            raise ValueError("title must not be empty")
        if not self.author.strip():
            raise ValueError("author must not be empty")
        if self.year is not None and not MIN_YEAR <= self.year <= MAX_YEAR:
            raise ValueError(f"year must be between {MIN_YEAR} and {MAX_YEAR}")

    @property
    def key(self) -> tuple[str, str]:
        return self.title, self.author

    @property
    def is_recent(self) -> bool:
        """Рік відомий і не раніший за RECENT_SINCE."""
        return self.year is not None and self.year >= RECENT_SINCE

    @property
    def decade(self) -> int | None:
        """Десятиліття публікації: 2024 → 2020; None, якщо рік невідомий."""
        return None if self.year is None else self.year // 10 * 10
