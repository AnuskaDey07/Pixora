"""Saving results to the library, and re-queuing missing search indexes.

These need a real Postgres with pgvector. Set TEST_DATABASE_URL to a throwaway
database whose name contains "test" (its tables are dropped). Skipped otherwise.
"""
from __future__ import annotations

import io
import os
import threading
import time
import uuid
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import pytest
from flask_jwt_extended import create_access_token
from PIL import Image as PILImage
from sqlalchemy import text
from sqlalchemy.engine import make_url

from app import create_app
from app.config import get_settings
from app.extensions import db, limiter
from app.models.embedding import Embedding
from app.models.image import Image
from app.models.job import Job
from app.models.user import User
from app.services import storage
from app.tasks.celery_app import celery_app
from app.tasks.maintenance import retry_missing_embeddings

DB_URL = os.environ.get("TEST_DATABASE_URL")
pytestmark = pytest.mark.skipif(not DB_URL, reason="TEST_DATABASE_URL is not set")


def _png() -> bytes:
    buf = io.BytesIO()
    PILImage.new("RGB", (40, 30), "red").save(buf, "PNG")
    return buf.getvalue()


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
        User.query.delete()  # images, jobs and embeddings cascade
        db.session.commit()


@pytest.fixture(autouse=True)
def files(monkeypatch):
    """In-memory stand-in for MinIO."""
    blobs: dict = {}
    monkeypatch.setattr(storage, "upload_bytes", lambda b, k, data, mime: blobs.__setitem__((b, k), data))
    monkeypatch.setattr(storage, "download_bytes", lambda b, k: blobs[(b, k)])
    monkeypatch.setattr(storage, "presigned_url", lambda b, k, *a, **kw: f"http://files/{b}/{k}")
    return blobs


@pytest.fixture(autouse=True)
def queued(monkeypatch):
    """Record Celery messages instead of sending them."""
    sent: list = []

    def send_task(name, args=None, queue=None, **kw):
        sent.append((name, queue))
        return SimpleNamespace(id=uuid.uuid4().hex)

    monkeypatch.setattr(celery_app, "send_task", send_task)
    return sent


def _user():
    user = User(email=f"{uuid.uuid4().hex}@example.com", password_hash="x")
    db.session.add(user)
    db.session.commit()
    return user


def _auth(user):
    return {"Authorization": "Bearer " + create_access_token(identity=str(user.id))}


def _image(user, name="cat.png", age=timedelta(hours=1)):
    image = Image(
        user_id=user.id, original_key="k", filename=name, mime="image/png",
        size_bytes=1, width=1, height=1, created_at=datetime.now(timezone.utc) - age,
    )
    db.session.add(image)
    db.session.commit()
    return image


def _job(user, image, type="resize", status="done", result_key=None, age=timedelta()):
    job = Job(
        user_id=user.id, image_id=image.id, type=type, status=status, result_key=result_key,
        params={}, meta={}, created_at=datetime.now(timezone.utc) - age,
    )
    db.session.add(job)
    db.session.commit()
    return job


def _finished_job(user, files):
    files[("results", "resized/out.png")] = _png()
    return _job(user, _image(user), result_key="resized/out.png")


def _job_types(image_id):
    return sorted(j.type for j in Job.query.filter_by(image_id=uuid.UUID(image_id)))


# ── Save to library ──────────────────────────────────────────

def test_saving_creates_a_library_image_and_queues_checks(app, files):
    user = _user()
    job = _finished_job(user, files)

    res = app.test_client().post(f"/api/jobs/{job.id}/save", headers=_auth(user))

    assert res.status_code == 201
    assert res.json["filename"] == "cat_resize.png"
    assert _job_types(res.json["id"]) == ["detect_nsfw", "embed"]


def test_saving_twice_returns_the_same_image(app, files):
    user = _user()
    path, headers = f"/api/jobs/{_finished_job(user, files).id}/save", _auth(user)

    first = app.test_client().post(path, headers=headers)
    second = app.test_client().post(path, headers=headers)

    assert (first.status_code, second.status_code) == (201, 200)
    assert first.json["id"] == second.json["id"]


def test_simultaneous_saves_make_one_copy(app, files, monkeypatch):
    user = _user()
    path, headers = f"/api/jobs/{_finished_job(user, files).id}/save", _auth(user)

    def slow_download(bucket, key):
        time.sleep(0.5)  # keep the first request busy while the second arrives
        return files[(bucket, key)]

    monkeypatch.setattr(storage, "download_bytes", slow_download)
    responses = []
    threads = [
        threading.Thread(target=lambda: responses.append(app.test_client().post(path, headers=headers)))
        for _ in range(2)
    ]
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    assert sorted(r.status_code for r in responses) == [200, 201]
    assert responses[0].json["id"] == responses[1].json["id"]


def test_cannot_save_another_users_result(app, files):
    job = _finished_job(_user(), files)

    res = app.test_client().post(f"/api/jobs/{job.id}/save", headers=_auth(_user()))

    assert res.status_code == 404
    assert Image.query.count() == 1


def test_job_without_a_result_cannot_be_saved(app):
    user = _user()
    job = _job(user, _image(user), type="detect_ai")

    res = app.test_client().post(f"/api/jobs/{job.id}/save", headers=_auth(user))

    assert res.status_code == 400
    assert res.json["error"] == "no_result"


# ── Re-queuing missing search indexes ────────────────────────

def _requeued_names():
    return sorted(
        j.image.filename
        for j in Job.query.filter(Job.type == "embed", Job.celery_task_id.isnot(None))
    )


def test_only_unindexed_idle_images_are_requeued(queued):
    user = _user()
    _image(user, "missing")
    _image(user, "just_uploaded", age=timedelta())
    indexed = _image(user, "indexed")
    db.session.add(Embedding(image_id=indexed.id, vector=[0.1] * 512, dim=512, model_name="m"))
    _job(user, _image(user, "in_progress"), type="embed", status="pending")

    assert retry_missing_embeddings.run() == {"queued": 1}
    assert _requeued_names() == ["missing"]
    assert queued == [("app.tasks.search.embed_task", "ml")]
    # The job it just queued is pending, so a second run adds nothing.
    assert retry_missing_embeddings.run() == {"queued": 0}


@pytest.mark.parametrize(
    "failures, age, expected",
    [
        (2, timedelta(), 1),        # still under the limit
        (3, timedelta(), 0),        # gave up for now
        (3, timedelta(days=2), 1),  # old failures no longer count
    ],
)
def test_retries_are_limited(failures, age, expected):
    user = _user()
    image = _image(user)
    for _ in range(failures):
        _job(user, image, type="embed", status="failed", age=age)

    assert retry_missing_embeddings.run() == {"queued": expected}
