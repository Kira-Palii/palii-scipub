from typing import Any

import pytest
from pydantic import ValidationError

from scipub.services.schemas import PublicationIn


def test_raw_values_are_converted() -> None:
    raw = {"title": "  Deep   LEARNING ", "author": " Ivan   Ivanenko ", "year": "2024"}
    result = PublicationIn.model_validate(raw | {"primary_category": "cs.LG"}).to_domain()
    assert result.key == ("deep learning", "Ivan Ivanenko")
    assert (result.year, result.category) == (2024, "cs.LG")


def test_field_name_works_alongside_alias(row: dict[str, Any]) -> None:
    assert PublicationIn.model_validate(row).category == "cs.LG"


@pytest.mark.parametrize(
    ("raw", "expected"),
    [("2024", 2024), (2024, 2024), ("n.d.", None), ("", None), (None, None)],
)
def test_year_is_parsed(row: dict[str, Any], raw: object, expected: int | None) -> None:
    assert PublicationIn.model_validate(row | {"year": raw}).year == expected


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("title", ""),
        ("title", "   "),
        ("title", None),
        ("title", "x" * 301),
        ("author", ""),
        ("year", "-100"),
        ("year", 1499),
        ("year", 2101),
    ],
)
def test_broken_field_is_rejected(row: dict[str, Any], field: str, value: object) -> None:
    with pytest.raises(ValidationError) as exc:
        PublicationIn.model_validate(row | {field: value})
    assert [error["loc"][0] for error in exc.value.errors()] == [field]


def test_every_broken_field_is_reported() -> None:
    with pytest.raises(ValidationError) as exc:
        PublicationIn.model_validate({"title": "   ", "year": "-100"})
    assert {error["loc"][0] for error in exc.value.errors()} == {"title", "author", "year"}
