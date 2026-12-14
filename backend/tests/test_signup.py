"""Accounts are only created after the email address is verified.

Needs a throwaway Postgres like the other database tests (TEST_DATABASE_URL).
"""
from __future__ import annotations

import os
from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import text
from sqlalchemy.engine import make_url

from app import create_app
from app.config import get_settings
from app.extensions import db, limiter
from app.models.otp import OTPVerification
from app.models.user import User

DB_URL = os.environ.get("TEST_DATABASE_URL")
pytestmark = pytest.mark.skipif(not DB_URL, reason="TEST_DATABASE_URL is not set")


@pytest.fixture(scope="module")
def app():
    assert "test" in (make_url(DB_URL).database or ""), "refusing to wipe a non-test database"
    with pytest.MonkeyPatch.context() as mp:
        mp.setenv("DATABASE_URL", DB_URL)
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
        OTPVerification.query.delete()
        db.session.commit()


def test_sign_up_without_a_code_is_gone(app):
    res = app.test_client().post("/api/auth/register", json={"email": "a@example.com", "password": "password123"})
    assert res.status_code == 404
    assert User.query.count() == 0


def test_sign_up_needs_the_right_code(app, monkeypatch):
    monkeypatch.setattr("app.extensions.mail.send", lambda msg: None)
    expires = datetime.now(timezone.utc) + timedelta(minutes=10)
    db.session.add(OTPVerification(email="a@example.com", otp_code="123456", expires_at=expires))
    db.session.commit()
    body = {"email": "a@example.com", "password": "password123"}
    client = app.test_client()

    assert client.post("/api/auth/register-with-otp", json={**body, "otp": "000000"}).status_code == 400
    assert User.query.count() == 0
    assert client.post("/api/auth/register-with-otp", json={**body, "otp": "123456"}).status_code == 201
    assert client.post("/api/auth/login", json=body).status_code == 200
