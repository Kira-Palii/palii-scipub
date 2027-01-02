"""Що саме приймає й повертає HTTP-інтерфейс."""

from pydantic import BaseModel, ConfigDict, Field

from ..domain.models import MAX_YEAR, MIN_YEAR, Publication
from ..domain.text import normalize_title


class PublicationOut(BaseModel):
    """Публікація у відповіді API."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    author: str
    year: int | None = None
    category: str


class PublicationCreate(BaseModel):
    """Тіло запиту на створення публікації."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    title: str = Field(min_length=1, max_length=300)
    author: str = Field(min_length=1, max_length=200)
    year: int | None = Field(default=None, ge=MIN_YEAR, le=MAX_YEAR)
    category: str = Field(default="", max_length=100)

    def to_domain(self) -> Publication:
        return Publication(
            title=normalize_title(self.title),
            author=" ".join(self.author.split()),
            year=self.year,
            category=self.category,
        )


class Page(BaseModel):
    """Сторінка результатів разом із загальною кількістю."""

    items: list[PublicationOut]
    total: int
    limit: int
    offset: int


class CategoryCount(BaseModel):
    category: str
    publications: int


class Health(BaseModel):
    status: str
    publications: int


class ErrorOut(BaseModel):
    detail: str
