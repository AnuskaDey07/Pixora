"""Sign in with Google.

Needs a throwaway Postgres like the other database tests (TEST_DATABASE_URL).
Google itself is never called: token checking is replaced in each test.
"""
from __future__ import annotations

import os

import pytest
from sqlalchemy import text
from sqlalchemy.engine import make_url

from app import create_app
from app.config import get_settings
from app.extensions import db, limiter
from app.models.user import User

DB_URL = os.environ.get("TEST_DATABASE_URL")
pytestmark = pytest.mark.skipif(not DB_URL, reason="TEST_DATABASE_URL is not set")


@pytest.fixture(scope="module")
def app():
    assert "test" in (make_url(DB_URL).database or ""), "refusing to wipe a non-test database"
    with pytest.MonkeyPatch.context() as mp:
        mp.setenv("DATABASE_URL", DB_URL)
        mp.setenv("GOOGLE_CLIENT_ID", "test-client")
        get_settings.cache_clear()
        application = create_app()
        mp.setattr(limiter, "enabled", False)
        with application.app_context():
            db.session.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
            db.session.commit()
            db.drop_all()
            db.create_all()
        yield application
        with application.app_context():
            db.drop_all()
    get_settings.cache_clear()


@pytest.fixture(autouse=True)
def clean_db(app):
    with app.app_context():
        yield
        db.session.rollback()
        User.query.delete()
        db.session.commit()


def _google_says(monkeypatch, claims=None, error=None):
    def verify(credential, request, audience, **kw):
        assert audience == "test-client"
        if error:
            raise error
        return claims

    monkeypatch.setattr("google.oauth2.id_token.verify_oauth2_token", verify)


def _sign_in(app):
    return app.test_client().post("/api/auth/google", json={"credential": "token"})


def test_first_sign_in_creates_one_account(app, monkeypatch):
    _google_says(monkeypatch, {"email": "New@Example.com", "email_verified": True})
    first, second = _sign_in(app), _sign_in(app)
    assert first.status_code == second.status_code == 200
    assert first.json["access_token"] and first.json["refresh_token"]
    assert first.json["user"]["email"] == "new@example.com"
    assert first.json["user"]["id"] == second.json["user"]["id"]
    assert User.query.count() == 1


def test_existing_account_is_reused(app, monkeypatch):
    db.session.add(User(email="a@example.com", password_hash="x", role="admin"))
    db.session.commit()
    _google_says(monkeypatch, {"email": "a@example.com", "email_verified": True})
    assert _sign_in(app).json["user"]["role"] == "admin"
    assert User.query.count() == 1


def test_disabled_account_is_refused(app, monkeypatch):
    db.session.add(User(email="off@example.com", password_hash="x", is_active=False))
    db.session.commit()
    _google_says(monkeypatch, {"email": "off@example.com", "email_verified": True})
    res = _sign_in(app)
    assert res.status_code == 403 and res.json["error"] == "account_disabled"


def test_bad_token_and_unverified_email_create_nothing(app, monkeypatch):
    _google_says(monkeypatch, error=ValueError("bad signature"))
    assert _sign_in(app).json["error"] == "invalid_google_token"
    _google_says(monkeypatch, {"email": "a@example.com", "email_verified": False})
    assert _sign_in(app).json["error"] == "email_not_verified"
    assert User.query.count() == 0
