import pytest
from sqlalchemy.orm import Session

from scipub.domain.models import Publication
from scipub.storage.repository import SqlPublicationRepository


def paper(
    title: str, year: int | None = 2024, category: str = "cs.LG", author: str = "Ivanenko"
) -> Publication:
    return Publication(title=title, author=author, year=year, category=category)


def test_empty_storage(session: Session) -> None:
    repository = SqlPublicationRepository(session)
    assert repository.count() == 0
    assert repository.top_categories() == []
    assert repository.average_year() is None


def test_written_publication_is_read_back(session: Session) -> None:
    repository = SqlPublicationRepository(session)
    assert repository.add_many([paper("a")]) == 1
    assert repository.by_category("cs.LG") == [paper("a")]


def test_second_write_adds_nothing(session: Session) -> None:
    repository = SqlPublicationRepository(session)
    items = [paper("a"), paper("b")]
    assert repository.add_many(items) == 2
    assert repository.add_many(items) == 0
    assert repository.count() == 2


def test_duplicate_inside_one_batch(session: Session) -> None:
    assert SqlPublicationRepository(session).add_many([paper("a"), paper("a")]) == 1


def test_same_title_by_another_author_is_new_row(session: Session) -> None:
    items = [paper("a"), paper("a", author="Petrenko")]
    assert SqlPublicationRepository(session).add_many(items) == 2


@pytest.mark.parametrize("batch_size", [1, 2, 3, 100_000])
def test_batch_size_does_not_change_result(session: Session, batch_size: int) -> None:
    repository = SqlPublicationRepository(session, batch_size=batch_size)
    assert repository.add_many(paper(f"paper {i}") for i in range(5)) == 5


def test_invalid_batch_size_is_rejected(session: Session) -> None:
    with pytest.raises(ValueError, match="batch size"):
        SqlPublicationRepository(session, batch_size=0)


def test_category_is_sorted_by_year_with_unknown_last(session: Session) -> None:
    repository = SqlPublicationRepository(session)
    repository.add_many(
        [paper("old", 2001), paper("unknown", None), paper("new", 2025), paper("x", 2026, "q-bio")]
    )
    assert [p.title for p in repository.by_category("cs.LG")] == ["new", "old", "unknown"]


def test_top_categories_are_limited_and_sorted(session: Session) -> None:
    repository = SqlPublicationRepository(session)
    repository.add_many([paper("a"), paper("b"), paper("c", category="q-bio")])
    assert repository.top_categories(1) == [("cs.LG", 2)]


def test_average_year_ignores_null(session: Session) -> None:
    repository = SqlPublicationRepository(session)
    repository.add_many([paper("a", 2020), paper("b", 2024), paper("c", None)])
    assert repository.average_year() == 2022
