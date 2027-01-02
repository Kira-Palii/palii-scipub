from dataclasses import FrozenInstanceError
from typing import Any

import pytest

from scipub.domain.models import Publication


def make(**overrides: Any) -> Publication:
    """Будує коректну публікацію, замінюючи лише потрібні поля."""
    data: dict[str, Any] = {
        "title": "deep learning",
        "author": "Ivanenko",
        "year": 2024,
        "category": "cs.LG",
    }
    return Publication(**(data | overrides))


@pytest.mark.parametrize(
    ("overrides", "message"),
    [
        ({"title": ""}, "title must not be empty"),
        ({"title": "   "}, "title must not be empty"),
        ({"author": ""}, "author must not be empty"),
        ({"year": 0}, "year must be between"),
        ({"year": -5}, "year must be between"),
        ({"year": 1499}, "year must be between"),
        ({"year": 2101}, "year must be between"),
    ],
)
def test_invalid_publication_is_rejected(overrides: dict[str, Any], message: str) -> None:
    with pytest.raises(ValueError, match=message):
        make(**overrides)


@pytest.mark.parametrize("year", [None, 1500, 2100])
def test_boundary_years_are_accepted(year: int | None) -> None:
    assert make(year=year).year == year


def test_key_is_title_and_author() -> None:
    assert make().key == ("deep learning", "Ivanenko")


def test_equal_publications_merge_in_set() -> None:
    assert len({make(), make()}) == 1


def test_field_cannot_be_changed() -> None:
    publication = make()
    with pytest.raises(FrozenInstanceError):
        publication.year = 2025  # type: ignore[misc]  # саме заборону й перевіряємо


@pytest.mark.parametrize(
    ("year", "expected"), [(None, False), (2022, False), (2023, True), (2026, True)]
)
def test_is_recent(year: int | None, expected: bool) -> None:
    assert make(year=year).is_recent is expected


@pytest.mark.parametrize(
    ("year", "expected"), [(None, None), (2019, 2010), (2020, 2020), (2029, 2020), (2030, 2030)]
)
def test_decade(year: int | None, expected: int | None) -> None:
    assert make(year=year).decade == expected
