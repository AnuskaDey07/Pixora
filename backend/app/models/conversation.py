"""Chat models: conversations, messages, steps."""
from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy import ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.extensions import db
from app.models.base import TimestampMixin, UUIDMixin

STEP_TERMINAL = {"done", "failed", "timeout", "skipped"}


class Conversation(UUIDMixin, TimestampMixin, db.Model):
    __tablename__ = "conversations"

    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    title: Mapped[str] = mapped_column(String(200), nullable=False, default="New chat")

    messages: Mapped[list["Message"]] = relationship(
        back_populates="conversation",
        cascade="all, delete-orphan",
        order_by="Message.created_at",
    )
    steps: Mapped[list["Step"]] = relationship(
        back_populates="conversation",
        cascade="all, delete-orphan",
        order_by="Step.position",
    )


class Message(UUIDMixin, TimestampMixin, db.Model):
    __tablename__ = "messages"

    conversation_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("conversations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    role: Mapped[str] = mapped_column(String(10), nullable=False)  # user | assistant
    text: Mapped[str] = mapped_column(Text, nullable=False, default="")

    conversation: Mapped["Conversation"] = relationship(back_populates="messages")
    steps: Mapped[list["Step"]] = relationship(
        back_populates="message", order_by="Step.position"
    )


class Step(UUIDMixin, TimestampMixin, db.Model):
    __tablename__ = "steps"

    conversation_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("conversations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    message_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("messages.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    position: Mapped[int] = mapped_column(Integer, nullable=False)

    tool: Mapped[str] = mapped_column(String(50), nullable=False)
    params: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False, default=dict)

    input_image_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("images.id", ondelete="SET NULL"), nullable=True
    )
    output_image_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("images.id", ondelete="SET NULL"), nullable=True
    )
    job_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("jobs.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    # pending | running | done | failed | timeout | skipped
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="pending")

    conversation: Mapped["Conversation"] = relationship(back_populates="steps")
    message: Mapped["Message"] = relationship(back_populates="steps")

    __table_args__ = (
        UniqueConstraint("conversation_id", "position", name="uq_steps_conv_position"),
    )