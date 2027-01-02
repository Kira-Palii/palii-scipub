from pydantic import BaseModel, ConfigDict, Field, field_validator

from ..domain.models import MAX_YEAR, MIN_YEAR, Publication
from ..domain.parsing import parse_year
from ..domain.text import normalize_title


class PublicationIn(BaseModel):
    """Сирий запис із файлу чи API: приймає неідеальні дані й пояснює помилки."""

    model_config = ConfigDict(populate_by_name=True, str_strip_whitespace=True)

    title: str = Field(min_length=1, max_length=300)
    author: str = Field(min_length=1, max_length=200)
    year: int | None = Field(default=None, ge=MIN_YEAR, le=MAX_YEAR)
    category: str = Field(default="", max_length=100, alias="primary_category")

    @field_validator("year", mode="before")
    @classmethod
    def unknown_year(cls, value: object) -> int | None:
        return parse_year(value)  # «n.d.» — рік невідомий, а не битий запис

    @field_validator("title")
    @classmethod
    def normalize(cls, value: str) -> str:
        return normalize_title(value)  # те саме правило, що й у домені

    @field_validator("author")
    @classmethod
    def collapse_spaces(cls, value: str) -> str:
        return " ".join(value.split())

    def to_domain(self) -> Publication:
        return Publication(
            title=self.title,
            author=self.author,
            year=self.year,
            category=self.category,
        )
