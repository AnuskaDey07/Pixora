import pytest

from app.api.search import _parse_limit, _safe_score


@pytest.mark.parametrize("value,expected", [
    (None, 20), ("abc", 20), (float("inf"), 20),
    ("5", 5), (0, 1), (-3, 1), (500, 50),
])
def test_parse_limit(value, expected):
    assert _parse_limit(value) == expected


def test_safe_score():
    assert _safe_score(0.25) == 0.75
    assert _safe_score(float("nan")) is None
