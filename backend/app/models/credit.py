"""Credit ledger: one row for every change to a user's credit balance."""
from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, Integer, String, func, text
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.extensions import db
from app.models.base import UUIDMixin

# Every reason a balance can change. Kept here so the service and the admin pages agree.
REASONS = (
    "opening_balance",  # balance that existed before the ledger was introduced
    "signup_grant",
    "purchase",
    "job_charge",
    "job_refund",
    "admin_adjust",
    "promo",
)


class CreditLedger(UUIDMixin, db.Model):
    """Append-only. Rows are never updated or deleted; a mistake is fixed with a new row.

    users.credits is the running total of these rows (balance_after on the newest one).
    Write rows only through app.services.credits.apply().
    """

    __tablename__ = "credit_ledger"

    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    delta: Mapped[int] = mapped_column(Integer, nullable=False)  # + adds credits, - spends them
    balance_after: Mapped[int] = mapped_column(Integer, nullable=False)
    reason: Mapped[str] = mapped_column(String(30), nullable=False)

    job_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("jobs.id", ondelete="SET NULL"), nullable=True
    )
    payment_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("payments.id", ondelete="SET NULL"), nullable=True
    )
    # The admin who made the change, for admin_adjust rows.
    actor_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    meta: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False, default=dict)

    # clock_timestamp(), not now(): two rows written in one transaction must still sort in order.
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.clock_timestamp()
    )

    __table_args__ = (
        CheckConstraint("delta <> 0", name="ck_credit_ledger_delta_nonzero"),
        Index("ix_credit_ledger_user_created", "user_id", "created_at"),
        # A job is charged once and refunded once, however many times the code runs.
        Index(
            "uq_credit_ledger_job_reason",
            "job_id",
            "reason",
            unique=True,
            postgresql_where=text("job_id IS NOT NULL"),
        ),
        # A payment adds its credits once, even if the webhook is delivered twice.
        Index(
            "uq_credit_ledger_payment_purchase",
            "payment_id",
            unique=True,
            postgresql_where=text("reason = 'purchase' AND payment_id IS NOT NULL"),
        ),
    )

    def __repr__(self) -> str:
        return f"<CreditLedger {self.user_id} {self.delta:+d} {self.reason}>"
