import pytest

from scipub.domain.parsing import parse_year
from scipub.domain.text import normalize_title, truncate_title


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("Deep Learning", "deep learning"),
        ("  Deep   Learning  ", "deep learning"),
        ("DEEP\tLEARNING\n", "deep learning"),
        ("КВАНТОВІ обчислення", "квантові обчислення"),
        ("", ""),
    ],
)
def test_normalize_title(raw: str, expected: str) -> None:
    assert normalize_title(raw) == expected


@pytest.mark.parametrize(
    ("limit", "expected"),
    [(10, "abcdef"), (6, "abcdef"), (5, "abcd…"), (1, "…")],
)
def test_truncate_title(limit: int, expected: str) -> None:
    assert truncate_title("abcdef", limit) == expected


def test_truncate_title_rejects_invalid_limit() -> None:
    with pytest.raises(ValueError, match="limit must be at least 1"):
        truncate_title("abc", 0)


@pytest.mark.parametrize(
    ("raw", "expected"),
    [("2024", 2024), (2024, 2024), ("n.d.", None), ("", None), (None, None), ([2024], None)],
)
def test_parse_year(raw: object, expected: int | None) -> None:
    assert parse_year(raw) == expected
