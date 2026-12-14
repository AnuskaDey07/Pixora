"""add profile photo and banner to users

Revision ID: d41f7a2c9e10
Revises: 689363162753
Create Date: 2026-12-14 09:00:00.000000

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = 'd41f7a2c9e10'
down_revision = '689363162753'
branch_labels = None
depends_on = None


def upgrade():
    op.add_column('users', sa.Column('avatar_key', sa.String(length=255), nullable=True))
    op.add_column('users', sa.Column('banner_key', sa.String(length=255), nullable=True))


def downgrade():
    op.drop_column('users', 'banner_key')
    op.drop_column('users', 'avatar_key')
