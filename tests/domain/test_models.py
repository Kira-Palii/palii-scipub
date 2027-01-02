from dataclasses import FrozenInstanceError

import pytest

from scipub.domain.models import Publication


@pytest.mark.parametrize(
    "title, author, year",
    [
        (" ", "Ivanenko", 2024),  # порожня назва
        ("deep learning", "", 2024),  # порожній автор
        ("deep learning", "Ivanenko", -5),  # від'ємний рік
        ("deep learning", "Ivanenko", 0),  # нульовий рік
        ("deep learning", "Ivanenko", 20240),  # зайва цифра
    ],
)
def test_invalid_publication_rejected(title: str, author: str, year: int) -> None:
    with pytest.raises(ValueError):
        Publication(title, author, year, "cs.LG")


def test_unknown_year_is_allowed() -> None:
    assert Publication("deep learning", "Ivanenko", None, "cs.LG").year is None


def test_frozen_model_is_hashable() -> None:
    a = Publication("deep learning", "Ivanenko", 2024, "cs.LG")
    b = Publication("deep learning", "Ivanenko", 2024, "cs.LG")
    assert len({a, b}) == 1


def test_field_cannot_be_changed() -> None:
    publication = Publication("deep learning", "Ivanenko", 2024, "cs.LG")
    with pytest.raises(FrozenInstanceError):
        publication.year = 2025  # type: ignore[misc]  # саме заборону й перевіряємо


@pytest.mark.parametrize("year, expected", [(None, False), (2022, False), (2023, True)])
def test_is_recent(year: int | None, expected: bool) -> None:
    assert Publication("deep learning", "Ivanenko", year, "cs.LG").is_recent is expected
