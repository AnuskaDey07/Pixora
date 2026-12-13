"""Which websites may call the API from a browser."""
from __future__ import annotations

import pytest

from app import create_app
from app.config import get_settings

SITE = "https://app.example.com"
OTHER = "https://evil.example.net"


def _allowed_origin(monkeypatch, configured: str, origin: str) -> str | None:
    """The Access-Control-Allow-Origin header a browser preflight would receive."""
    monkeypatch.setenv("CORS_ALLOWED_ORIGINS", configured)
    monkeypatch.setenv("DATABASE_URL", "postgresql+psycopg://x:x@localhost:5432/x")  # never connected
    get_settings.cache_clear()
    res = create_app().test_client().options(
        "/api/auth/login",
        headers={"Origin": origin, "Access-Control-Request-Method": "POST"},
    )
    return res.headers.get("Access-Control-Allow-Origin")


@pytest.fixture(autouse=True)
def fresh_settings():
    yield
    get_settings.cache_clear()


def test_no_other_site_is_allowed_by_default(monkeypatch):
    assert _allowed_origin(monkeypatch, "", OTHER) is None


@pytest.mark.parametrize("configured", [SITE, f"{SITE}/", f"http://localhost:3000, {SITE}"])
def test_listed_site_is_allowed(monkeypatch, configured):
    assert _allowed_origin(monkeypatch, configured, SITE) == SITE


def test_unlisted_site_is_refused(monkeypatch):
    assert _allowed_origin(monkeypatch, SITE, OTHER) is None
