"""The only code allowed to change a user's credit balance.

Every change goes through apply(): the balance update and its ledger row are written
together, so users.credits always equals the newest ledger row's balance_after.
Never assign to user.credits anywhere else.
"""
from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy import select, text
from sqlalchemy.exc import IntegrityError

from app.extensions import db
from app.models.credit import REASONS, CreditLedger
from app.models.user import User


class InsufficientCredits(Exception):
    def __init__(self, balance: int, required: int):
        super().__init__(f"need {required} credits, have {balance}")
        self.balance = balance
        self.required = required


class UnknownUser(Exception):
    pass


class DuplicateEntry(Exception):
    """The same job or payment was already recorded for this reason (a retry or a repeat delivery)."""


def apply(
    user_id: uuid.UUID,
    delta: int,
    reason: str,
    *,
    job_id: uuid.UUID | None = None,
    payment_id: uuid.UUID | None = None,
    actor_id: uuid.UUID | None = None,
    meta: dict[str, Any] | None = None,
    commit: bool = True,
) -> int:
    """Add `delta` credits (negative to spend) and record it. Returns the new balance.

    Raises InsufficientCredits if a spend would take the balance below zero,
    DuplicateEntry if this job/payment was already recorded for this reason, and
    UnknownUser if there is no such user. Nothing is changed on any of these.

    With commit=False the caller's transaction stays open, so the change can be saved
    together with other work (for example creating the job that is being charged for).
    """
    if reason not in REASONS:
        raise ValueError(f"unknown credit reason: {reason}")
    if not isinstance(delta, int) or isinstance(delta, bool) or delta == 0:
        raise ValueError("delta must be a non-zero integer")

    try:
        # A savepoint: if anything below fails, the balance change and the ledger row
        # are undone together, and the caller's earlier work is left alone.
        with db.session.begin_nested():
            # One statement: the WHERE makes "enough credits?" and "take them" a single
            # atomic step, so two simultaneous spends cannot both win the same balance.
            row = db.session.execute(
                text(
                    "UPDATE users SET credits = credits + :delta, updated_at = now() "
                    "WHERE id = :uid AND credits + :delta >= 0 RETURNING credits"
                ),
                {"delta": delta, "uid": user_id},
            ).first()
            if row is None:
                raise _Refused
            new_balance = row[0]
            db.session.add(
                CreditLedger(
                    user_id=user_id,
                    delta=delta,
                    balance_after=new_balance,
                    reason=reason,
                    job_id=job_id,
                    payment_id=payment_id,
                    actor_id=actor_id,
                    meta=meta or {},
                )
            )
            db.session.flush()
    except _Refused:
        current = db.session.execute(select(User.credits).where(User.id == user_id)).scalar()
        if current is None:
            raise UnknownUser(str(user_id)) from None
        raise InsufficientCredits(balance=current, required=-delta) from None
    except IntegrityError as exc:
        # Only the two uniqueness rules mean "already recorded"; anything else is a real error.
        name = getattr(getattr(exc.orig, "diag", None), "constraint_name", None) or ""
        if name.startswith("uq_credit_ledger_"):
            raise DuplicateEntry(f"{reason} already recorded") from exc
        raise

    if commit:
        db.session.commit()
    # Cached User objects would still show the old balance.
    db.session.expire_all()
    return new_balance


class _Refused(Exception):
    """Internal: the guarded UPDATE matched no row."""


def balance(user_id: uuid.UUID) -> int:
    """The current balance, read fresh from the database."""
    value = db.session.execute(select(User.credits).where(User.id == user_id)).scalar()
    if value is None:
        raise UnknownUser(str(user_id))
    return value
