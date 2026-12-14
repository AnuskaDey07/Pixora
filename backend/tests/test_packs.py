import pytest

from app.services.packs import Pack, parse_packs


def test_parses_and_sorts():
    assert parse_packs("1000:1000, 100:100,500:500") == [
        Pack(100, 100),
        Pack(500, 500),
        Pack(1000, 1000),
    ]


@pytest.mark.parametrize("raw", ["", "100", "100:abc", "0:100", "100:-5", "100:100,100:200"])
def test_rejects_bad_lists(raw):
    with pytest.raises(ValueError):
        parse_packs(raw)
