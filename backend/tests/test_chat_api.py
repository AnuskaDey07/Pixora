"""Chat conversations end to end, with the workers replaced by finished jobs.

Needs a real Postgres with pgvector in TEST_DATABASE_URL, like the other database tests.
"""
from __future__ import annotations

import io
import os
import uuid

import pytest
from flask_jwt_extended import create_access_token
from PIL import Image as PILImage
from sqlalchemy import text
from sqlalchemy.engine import make_url

from app import create_app
from app.config import get_settings
from app.extensions import db, limiter
from app.models.job import Job
from app.models.user import User
from app.services import library, presence, storage
from app.tasks.celery_app import celery_app

DB_URL = os.environ.get("TEST_DATABASE_URL")
pytestmark = pytest.mark.skipif(not DB_URL, reason="TEST_DATABASE_URL is not set")


def _png() -> bytes:
    buf = io.BytesIO()
    PILImage.new("RGB", (64, 48), "red").save(buf, "PNG")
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
            db.session.execute(text("DROP SCHEMA public CASCADE; CREATE SCHEMA public; CREATE EXTENSION vector"))
            db.session.commit()
            db.create_all()
        yield application
    get_settings.cache_clear()


@pytest.fixture
def chat(app, monkeypatch):
    files = {}
    monkeypatch.setenv("GPU_ENABLED", "true")
    monkeypatch.delenv("PLANNER_API_KEY", raising=False)
    monkeypatch.setattr(storage, "upload_bytes", lambda b, k, d, m: files.__setitem__((b, k), d))
    monkeypatch.setattr(storage, "download_bytes", lambda b, k: files[(b, k)])
    monkeypatch.setattr(storage, "presigned_url", lambda b, k, *a, **kw: f"/{b}/{k}")
    monkeypatch.setattr(celery_app, "send_task", lambda *a, **kw: type("R", (), {"id": str(uuid.uuid4())}))
    monkeypatch.setattr(presence, "touch", lambda *a: None)
    monkeypatch.setattr(presence, "mute_job", lambda *a: None)

    with app.app_context():
        user = User(email=f"{uuid.uuid4().hex}@example.com", password_hash="x")
        db.session.add(user)
        db.session.commit()
        headers = {"Authorization": f"Bearer {create_access_token(identity=str(user.id))}"}
        client = app.test_client()

        class Chat:
            def __init__(self):
                self.user = user
                self.id = self.post("/sessions").get_json()["id"]

            def post(self, path, **body):
                return client.post(f"/api/chat{path}", json=body, headers=headers)

            def get(self, path):
                return client.get(f"/api/chat{path}", headers=headers).get_json()

            def send(self, content, **body):
                return self.post(f"/sessions/{self.id}/messages", content=content, **body).get_json()

            def advance(self, message):
                return self.post(f"/sessions/{self.id}/messages/{message['id']}/advance").get_json()

            def finish(self, message):
                """Play the worker: finish each queued job until the reply is complete."""
                for _ in range(20):
                    message = self.advance(message)
                    if message["status"] != "running":
                        return message
                    job = Job.query.filter_by(user_id=user.id, status="pending").filter(
                        Job.type.notin_(["embed", "detect_nsfw"])).first()
                    if job:
                        key = f"{uuid.uuid4()}.png"
                        storage.upload_bytes("results", key, _png(), "image/png")
                        job.status, job.result_key = "done", key
                        db.session.commit()
                raise AssertionError("never finished")

        yield Chat()
        db.session.rollback()


def test_generate_then_edit_the_result(chat):
    made = chat.finish(chat.send("a red boat")["assistant"])
    assert made["status"] == "done" and len(made["images"]) == 1

    edited = chat.finish(chat.send("make it night")["assistant"])
    job = Job.query.filter_by(user_id=chat.user.id, type="img2img").one()
    assert str(job.image_id) == made["images"][0]["id"]
    assert edited["images"][0]["id"] != made["images"][0]["id"]


def test_variations_chain_and_library(chat):
    many = chat.finish(chat.send("a kite", options={"count": 3})["assistant"])
    assert len(many["images"]) == 3
    assert len(chat.get("/images")) == 3


def test_references_are_passed_to_the_edit(chat):
    ids = [str(library.add_image(chat.user.id, _png(), f"{i}.png").id) for i in range(2)]
    chat.finish(chat.send("put them together", image_ids=ids)["assistant"])
    job = Job.query.filter_by(user_id=chat.user.id, type="img2img").one()
    assert str(job.image_id) == ids[0] and job.params["reference_image_ids"] == [ids[1]]


def test_advance_does_not_queue_twice(chat):
    reply = chat.send("a tree")["assistant"]
    chat.advance(reply)
    chat.advance(reply)
    assert Job.query.filter_by(user_id=chat.user.id, type="generate").count() == 1


def test_stop_retry_edit_rename_search_delete(chat):
    first = chat.send("a tall lighthouse")
    reply = first["assistant"]
    stopped = chat.post(f"/sessions/{chat.id}/messages/{reply['id']}/stop").get_json()
    assert stopped["status"] == "stopped"
    again = chat.post(f"/sessions/{chat.id}/messages/{reply['id']}/retry").get_json()
    assert again["status"] == "running"

    chat.send("a short lighthouse", replace_from=first["user"]["id"])
    assert [m["content"] for m in chat.get(f"/sessions/{chat.id}") if m["role"] == "user"] == ["a short lighthouse"]

    assert any(s["id"] == chat.id for s in chat.get("/sessions?q=short"))
    assert not chat.get("/sessions?q=%25")
    from_client = chat.post(f"/sessions/{chat.id}/images", image_id=str(uuid.uuid4()))
    assert from_client.status_code == 404


def test_new_prompt_after_a_picture_is_a_new_image(chat):
    chat.finish(chat.send("a red boat")["assistant"])
    chat.finish(chat.send("a green forest")["assistant"])
    assert Job.query.filter_by(user_id=chat.user.id, type="generate").count() == 2
    assert Job.query.filter_by(user_id=chat.user.id, type="img2img").count() == 0


def test_reply_edits_the_picture_it_points_at(chat):
    first = chat.finish(chat.send("a red boat")["assistant"])
    chat.finish(chat.send("a green forest")["assistant"])
    sent = chat.send("same but at night", reply_to=first["id"])
    assert sent["user"]["reply"]["image"]["id"] == first["images"][0]["id"]
    chat.finish(sent["assistant"])
    job = Job.query.filter_by(user_id=chat.user.id, type="img2img").one()
    assert str(job.image_id) == first["images"][0]["id"]
    assert chat.get(f"/sessions/{chat.id}")[-2]["reply"] is not None


def test_reply_to_a_message_from_another_chat_is_refused(chat):
    other = chat.post("/sessions").get_json()["id"]
    message = chat.post(f"/sessions/{other}/messages", content="a hill").get_json()["assistant"]
    assert chat.post(f"/sessions/{chat.id}/messages", content="x", reply_to=message["id"]).status_code == 404


def test_other_users_images_are_refused(chat):
    other = User(email=f"{uuid.uuid4().hex}@example.com", password_hash="x")
    db.session.add(other)
    db.session.commit()
    theirs = str(library.add_image(other.id, _png(), "theirs.png").id)
    response = chat.post(f"/sessions/{chat.id}/messages", content="edit", image_ids=[theirs])
    assert response.status_code == 404
