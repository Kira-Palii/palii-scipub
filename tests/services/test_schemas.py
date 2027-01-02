import pytest
from pydantic import ValidationError

from scipub.services.schemas import PublicationIn


def test_raw_values_are_converted() -> None:
    raw = {"title": "  Deep   LEARNING ", "author": "Ivanenko", "year": "2024"}
    result = PublicationIn.model_validate(raw | {"primary_category": "cs.LG"}).to_domain()
    assert (result.title, result.year, result.category) == ("deep learning", 2024, "cs.LG")


def test_field_name_works_alongside_alias() -> None:
    raw = {"title": "Dev", "author": "A", "category": "cs.AI"}
    assert PublicationIn.model_validate(raw).category == "cs.AI"


def test_text_year_becomes_unknown() -> None:
    raw = {"title": "Dev", "author": "A", "year": "n.d."}
    assert PublicationIn.model_validate(raw).year is None


def test_broken_record_reports_every_field() -> None:
    with pytest.raises(ValidationError) as exc:
        PublicationIn.model_validate({"title": "   ", "year": "-100"})
    assert {error["loc"][0] for error in exc.value.errors()} == {"title", "author", "year"}
