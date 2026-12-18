"""add chat pinning and message meta

Revision ID: e5a1c7b2d904
Revises: d41f7a2c9e10
Create Date: 2026-12-18 02:00:00
"""
from alembic import op
import sqlalchemy as sa


revision = "e5a1c7b2d904"
down_revision = "d41f7a2c9e10"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("chat_sessions", sa.Column("pinned", sa.Boolean(), nullable=False, server_default=sa.false()))
    op.add_column("chat_messages", sa.Column("meta", sa.JSON(), nullable=True))


def downgrade():
    op.drop_column("chat_messages", "meta")
    op.drop_column("chat_sessions", "pinned")
