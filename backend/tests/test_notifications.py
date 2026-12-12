from types import SimpleNamespace
from uuid import uuid4

import fakeredis
import pytest

from app.services import notifications, presence

presence_real_is_job_muted = presence.is_job_muted


def _job(**kw):
    base = dict(id=uuid4(), user_id=uuid4(), type="dehaze", status="done", result_key="dehazed/u/out.png")
    base.update(kw)
    return SimpleNamespace(**base)


@pytest.fixture
def mailbox(monkeypatch):
    sent = []
    monkeypatch.setattr(notifications, "_queue_email", lambda **kw: sent.append(kw))
    monkeypatch.setattr(notifications.presence, "is_job_muted", lambda job_id: False)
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


# ---- failures -------------------------------------------------------------

@pytest.fixture
def away(monkeypatch, mailbox):
    monkeypatch.setattr(notifications.presence, "is_present", lambda uid: False)
    monkeypatch.setattr(notifications, "get_settings", lambda: SimpleNamespace(result_link_days=7, app_url="http://app.test/"))
    return mailbox


@pytest.mark.parametrize("status,phrase", [("failed", "went wrong"), ("timeout", "too long")])
def test_failure_emails_plain_reason_without_raw_error(away, status, phrase):
    job = _job(status=status, result_key=None, error="Traceback: secret internals")
    assert notifications.notify_job_failed_if_away(job) is True
    mail = away[0]
    assert "didn't finish" in mail["subject"]
    assert mail["context"]["failed"] is True
    assert phrase in mail["context"]["reason"]
    assert mail["context"]["action_url"] == "http://app.test/editor"
    assert "secret" not in str(mail)


def test_failure_skipped_when_present_background_or_not_failed(monkeypatch, away):
    monkeypatch.setattr(notifications.presence, "is_present", lambda uid: True)
    assert notifications.notify_job_failed_if_away(_job(status="failed")) is False
    monkeypatch.setattr(notifications.presence, "is_present", lambda uid: False)
    assert notifications.notify_job_failed_if_away(_job(status="failed", type="embed")) is False
    assert notifications.notify_job_failed_if_away(_job(status="done")) is False
    assert away == []


# ---- the email template ---------------------------------------------------

def _render(**ctx):
    import pathlib
    import jinja2

    path = pathlib.Path(__file__).parents[1] / "app/templates/emails/job_done.html"
    return jinja2.Environment(autoescape=True).from_string(path.read_text()).render(
        email="a@b.co", timestamp="now", reference_id="abc12345", action_url="https://x/y", **ctx
    )


def test_template_done_is_green_with_download_button():
    html = _render(job_type="Dehaze", link_days=7)
    assert "Processing complete" in html and "#9ff0cf" in html
    assert "Download your result" in html and "7 days" in html


def test_template_failed_is_red_with_no_download():
    html = _render(job_type="Dehaze", failed=True, reason="It took too long and was stopped.")
    assert "Processing failed" in html and "#ff8fa3" in html
    assert "Open Pixora" in html and "too long" in html
    assert "Download your result" not in html and "Processing complete" not in html


def test_template_purchase_unchanged():
    html = _render(job_type="Credit Purchase", credits=500, amount="$5.00")
    assert "Payment confirmed" in html and "View your balance" in html


# ---- cancel ---------------------------------------------------------------

def test_cancelled_job_sends_no_email(monkeypatch, away):
    r = fakeredis.FakeRedis(decode_responses=True)
    monkeypatch.setattr(presence, "_r", lambda: r)
    monkeypatch.setattr(notifications.presence, "is_job_muted", presence_real_is_job_muted)
    job = _job()
    assert presence.is_job_muted(job.id) is False
    presence.mute_job(job.id)
    assert presence.is_job_muted(job.id) is True
    assert notifications.notify_job_done_if_away(job) is False
    assert notifications.notify_job_failed_if_away(_job(id=job.id, status="failed")) is False
    assert away == []
    assert notifications.notify_job_done_if_away(_job()) is True  # other jobs still email
