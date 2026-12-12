from types import SimpleNamespace
from uuid import uuid4

import fakeredis
import pytest

from app.services import notifications, presence


def _job(**kw):
    base = dict(id=uuid4(), user_id=uuid4(), type="dehaze", status="done", result_key="dehazed/u/out.png")
    base.update(kw)
    return SimpleNamespace(**base)


@pytest.fixture
def mailbox(monkeypatch):
    sent = []
    monkeypatch.setattr(notifications, "_queue_email", lambda **kw: sent.append(kw))
    monkeypatch.setattr(notifications, "get_settings", lambda: SimpleNamespace(result_link_days=30))
    monkeypatch.setattr(
        notifications.storage,
        "presigned_url",
        lambda bucket, key, secs, download_name=None: f"https://files/{key}?exp={secs}&name={download_name}",
    )
    monkeypatch.setattr(
        notifications.db, "session", SimpleNamespace(get=lambda model, uid: SimpleNamespace(email="a@b.co", is_active=True))
    )
    return sent


def test_away_user_gets_email_with_download_link(monkeypatch, mailbox):
    monkeypatch.setattr(notifications.presence, "is_present", lambda uid: False)
    job = _job()
    assert notifications.notify_job_done_if_away(job) is True
    mail = mailbox[0]
    assert mail["to"] == "a@b.co"
    assert mail["template_name"] == "job_done.html"
    assert "Dehaze" in mail["subject"]
    assert f"exp={7 * 86400}" in mail["context"]["action_url"]  # capped at 7 days
    assert f"name=pixora-dehaze-{str(job.id)[:8]}.png" in mail["context"]["action_url"]


def test_present_user_gets_no_email(monkeypatch, mailbox):
    monkeypatch.setattr(notifications.presence, "is_present", lambda uid: True)
    assert notifications.notify_job_done_if_away(_job()) is False
    assert mailbox == []


@pytest.mark.parametrize("kw", [
    {"status": "failed"}, {"result_key": ""}, {"result_key": None}, {"type": "embed"}, {"type": "detect_nsfw"},
])
def test_nothing_to_send(monkeypatch, mailbox, kw):
    monkeypatch.setattr(notifications.presence, "is_present", lambda uid: False)
    assert notifications.notify_job_done_if_away(_job(**kw)) is False
    assert mailbox == []


def test_disabled_user_gets_no_email(monkeypatch, mailbox):
    monkeypatch.setattr(notifications.presence, "is_present", lambda uid: False)
    monkeypatch.setattr(notifications.db, "session", SimpleNamespace(get=lambda m, u: SimpleNamespace(email="a@b.co", is_active=False)))
    assert notifications.notify_job_done_if_away(_job()) is False


def test_mail_failure_never_raises(monkeypatch, mailbox):
    monkeypatch.setattr(notifications.presence, "is_present", lambda uid: False)
    def boom(**kw): raise RuntimeError("broker down")
    monkeypatch.setattr(notifications, "_queue_email", boom)
    assert notifications.notify_job_done_if_away(_job()) is False


def test_presence_touch_clear_expire(monkeypatch):
    r = fakeredis.FakeRedis(decode_responses=True)
    monkeypatch.setattr(presence, "_r", lambda: r)
    monkeypatch.setattr(presence, "get_settings", lambda: SimpleNamespace(presence_idle_seconds=300))
    uid = uuid4()
    assert presence.is_present(uid) is False
    presence.touch(uid)
    assert presence.is_present(uid) is True
    assert 0 < r.ttl(f"presence:{uid}") <= 300
    presence.clear(uid)
    assert presence.is_present(uid) is False
