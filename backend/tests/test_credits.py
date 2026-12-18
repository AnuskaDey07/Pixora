"""Credit ledger: every balance change goes through services.credits.apply().

These need a real Postgres with pgvector. Set TEST_DATABASE_URL to a throwaway
database whose name contains "test" (its tables are dropped). Skipped otherwise.
"""
from __future__ import annotations

import os
import re
import threading
import uuid
from pathlib import Path
from types import SimpleNamespace

import pytest
from sqlalchemy import func, text
from sqlalchemy.engine import make_url
from sqlalchemy.exc import IntegrityError

from app import create_app
from app.config import get_settings
from app.extensions import db, limiter
from app.models.credit import CreditLedger
from app.models.job import Job
from app.models.payment import Payment
from app.models.user import User
from app.services import credits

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
        User.query.delete()  # jobs, payments and ledger rows cascade
        db.session.commit()


def _user(balance: int = 0) -> User:
    user = User(email=f"{uuid.uuid4().hex}@example.com", password_hash="x", credits=balance)
    db.session.add(user)
    db.session.commit()
    return user


def _job(user: User) -> Job:
    job = Job(user_id=user.id, type="generate", status="pending", params={}, meta={})
    db.session.add(job)
    db.session.commit()
    return job


def _rows(user_id):
    return CreditLedger.query.filter_by(user_id=user_id).order_by(CreditLedger.created_at).all()


# ── apply(): adding and spending ─────────────────────────────

def test_adding_credits_updates_balance_and_records_a_row(app):
    user = _user()

    assert credits.apply(user.id, 100, "purchase") == 100

    assert credits.balance(user.id) == 100
    (row,) = _rows(user.id)
    assert (row.delta, row.balance_after, row.reason) == (100, 100, "purchase")


def test_spending_takes_credits_and_records_a_negative_row(app):
    user = _user(10)
    job = _job(user)

    assert credits.apply(user.id, -4, "job_charge", job_id=job.id, meta={"tier": 3}) == 6

    (row,) = _rows(user.id)
    assert (row.delta, row.balance_after, row.job_id, row.meta) == (-4, 6, job.id, {"tier": 3})


def test_spending_everything_is_allowed(app):
    user = _user(5)

    assert credits.apply(user.id, -5, "job_charge") == 0


def test_cannot_spend_more_than_the_balance(app):
    user = _user(3)

    with pytest.raises(credits.InsufficientCredits) as err:
        credits.apply(user.id, -4, "job_charge")

    assert (err.value.balance, err.value.required) == (3, 4)
    assert credits.balance(user.id) == 3
    assert _rows(user.id) == []


def test_unknown_user(app):
    with pytest.raises(credits.UnknownUser):
        credits.apply(uuid.uuid4(), -1, "job_charge")
    with pytest.raises(credits.UnknownUser):
        credits.balance(uuid.uuid4())


@pytest.mark.parametrize("delta", [0, 1.5, True, "5", None])
def test_rejects_bad_amounts(app, delta):
    with pytest.raises(ValueError):
        credits.apply(_user(5).id, delta, "promo")


def test_rejects_unknown_reason(app):
    with pytest.raises(ValueError):
        credits.apply(_user(5).id, 1, "gift")


def test_database_refuses_a_negative_balance_even_without_the_service(app):
    user = _user(2)

    with pytest.raises(IntegrityError):
        db.session.execute(text("UPDATE users SET credits = -1 WHERE id = :u"), {"u": user.id})
    db.session.rollback()


# ── duplicates: a retry must not charge or credit twice ──────

def test_a_job_is_charged_once(app):
    user = _user(10)
    job = _job(user)
    credits.apply(user.id, -3, "job_charge", job_id=job.id)

    with pytest.raises(credits.DuplicateEntry):
        credits.apply(user.id, -3, "job_charge", job_id=job.id)

    assert credits.balance(user.id) == 7
    assert len(_rows(user.id)) == 1


def test_a_job_can_be_charged_and_then_refunded_once(app):
    user = _user(10)
    job = _job(user)
    credits.apply(user.id, -3, "job_charge", job_id=job.id)
    credits.apply(user.id, 3, "job_refund", job_id=job.id)

    with pytest.raises(credits.DuplicateEntry):
        credits.apply(user.id, 3, "job_refund", job_id=job.id)

    assert credits.balance(user.id) == 10
    assert [r.reason for r in _rows(user.id)] == ["job_charge", "job_refund"]


def test_duplicate_does_not_undo_the_callers_other_work(app):
    user = _user(10)
    job = _job(user)
    credits.apply(user.id, -3, "job_charge", job_id=job.id)

    user.credits  # load
    db.session.add(Job(user_id=user.id, type="resize", status="pending", params={}, meta={}))
    with pytest.raises(credits.DuplicateEntry):
        credits.apply(user.id, -3, "job_charge", job_id=job.id, commit=False)
    db.session.commit()

    assert Job.query.filter_by(user_id=user.id).count() == 2  # the extra job survived
    assert credits.balance(user.id) == 7


def test_commit_false_leaves_the_change_pending_until_the_caller_commits(app):
    user = _user(10)
    credits.apply(user.id, -4, "job_charge", commit=False)
    db.session.rollback()

    assert credits.balance(user.id) == 10
    assert _rows(user.id) == []


# ── simultaneous spends ──────────────────────────────────────

def test_simultaneous_spends_cannot_overspend(app):
    user = _user(10)
    user_id = user.id
    results: list[str] = []
    lock = threading.Lock()
    barrier = threading.Barrier(10)

    def spend():
        with app.app_context():
            barrier.wait()
            try:
                credits.apply(user_id, -3, "job_charge")
                outcome = "ok"
            except credits.InsufficientCredits:
                outcome = "refused"
            with lock:
                results.append(outcome)

    threads = [threading.Thread(target=spend) for _ in range(10)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    assert sorted(results) == ["ok"] * 3 + ["refused"] * 7  # 10 credits pay for exactly three
    assert credits.balance(user_id) == 1
    assert len(_rows(user_id)) == 3


# ── the ledger always explains the balance ───────────────────

def test_ledger_sum_matches_the_balance_after_many_changes(app):
    user = _user()
    jobs = [_job(user) for _ in range(3)]
    credits.apply(user.id, 50, "purchase")
    credits.apply(user.id, -7, "job_charge", job_id=jobs[0].id)
    credits.apply(user.id, -9, "job_charge", job_id=jobs[1].id)
    credits.apply(user.id, 9, "job_refund", job_id=jobs[1].id)
    credits.apply(user.id, 5, "admin_adjust")
    with pytest.raises(credits.InsufficientCredits):
        credits.apply(user.id, -500, "job_charge", job_id=jobs[2].id)

    total = db.session.query(func.sum(CreditLedger.delta)).filter_by(user_id=user.id).scalar()
    rows = _rows(user.id)
    assert total == credits.balance(user.id) == 48
    assert rows[-1].balance_after == 48
    assert [r.balance_after for r in rows] == [50, 43, 34, 43, 48]


# ── Stripe webhook ───────────────────────────────────────────

class _Session(dict):
    """Stripe objects answer both session["id"] and session.payment_status."""

    def __getattr__(self, name):
        try:
            return self[name]
        except KeyError:
            raise AttributeError(name) from None


def _paid_event(session_id, intent="pi_123"):
    session = _Session(id=session_id, payment_status="paid", payment_intent=intent)
    return {"id": "evt_1", "type": "checkout.session.completed", "data": {"object": session}}


@pytest.fixture
def stripe_event(monkeypatch):
    import stripe

    holder = SimpleNamespace(event=None)
    monkeypatch.setattr(stripe.Webhook, "construct_event", lambda *a, **k: holder.event)
    return holder


@pytest.fixture(autouse=True)
def no_email(monkeypatch):
    from app.tasks import emails

    monkeypatch.setattr(emails.send_email, "delay", lambda **kw: None)


def _payment(user, credits_purchased=500):
    payment = Payment(
        user_id=user.id, razorpay_order_id=f"cs_{uuid.uuid4().hex}",
        amount_paise=credits_purchased * 100, credits_purchased=credits_purchased, status="created",
    )
    db.session.add(payment)
    db.session.commit()
    return payment


def _post_webhook(app):
    return app.test_client().post("/api/payments/webhook", data=b"{}", headers={"Stripe-Signature": "x"})


def test_webhook_credits_through_the_ledger(app, stripe_event):
    user = _user(20)
    payment = _payment(user, 500)
    stripe_event.event = _paid_event(payment.razorpay_order_id)

    res = _post_webhook(app)

    assert res.status_code == 200 and res.json["status"] == "ok"
    assert credits.balance(user.id) == 520
    (row,) = _rows(user.id)
    assert (row.delta, row.balance_after, row.reason, row.payment_id) == (500, 520, "purchase", payment.id)
    assert db.session.get(Payment, payment.id).status == "paid"


def test_webhook_delivered_twice_credits_once(app, stripe_event):
    user = _user()
    payment = _payment(user, 100)
    stripe_event.event = _paid_event(payment.razorpay_order_id)

    first, second = _post_webhook(app), _post_webhook(app)

    assert first.json["status"] == "ok"
    assert second.json["status"] == "already_processed"
    assert credits.balance(user.id) == 100
    assert len(_rows(user.id)) == 1


def test_webhook_two_deliveries_at_the_same_moment_credit_once(app, stripe_event):
    user = _user()
    payment = _payment(user, 100)
    stripe_event.event = _paid_event(payment.razorpay_order_id)
    user_id = user.id
    statuses: list[str] = []
    barrier = threading.Barrier(2)

    def deliver():
        with app.app_context():
            barrier.wait()
            statuses.append(_post_webhook(app).json["status"])

    threads = [threading.Thread(target=deliver) for _ in range(2)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    assert sorted(statuses) == ["already_processed", "ok"]
    assert credits.balance(user_id) == 100


# ── guard: nobody bypasses the ledger ────────────────────────

def test_no_code_assigns_the_balance_directly():
    """user.credits must only change inside services/credits.py."""
    app_dir = Path(__file__).resolve().parent.parent / "app"
    pattern = re.compile(r"\.credits\s*(?:[+\-*/]?=)(?!=)")
    offenders = [
        f"{path.relative_to(app_dir)}:{n}: {line.strip()}"
        for path in app_dir.rglob("*.py")
        if path.name != "credits.py"
        for n, line in enumerate(path.read_text().splitlines(), 1)
        if pattern.search(line) and not line.lstrip().startswith("#")
    ]
    assert not offenders, "change balances with services.credits.apply():\n" + "\n".join(offenders)
