from pathlib import Path

from scipub.services.pipeline import load_publications


def test_output_is_stable() -> None:
    rows = load_publications(Path("data/publications.json"))
    assert len(rows) == 9
    assert rows[0].title == "deep learning in science"
    assert rows[0].year == 2024
    assert rows[1].year is None  # було 0
