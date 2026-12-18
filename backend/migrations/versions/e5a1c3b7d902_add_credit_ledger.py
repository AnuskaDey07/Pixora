"""add credit ledger

Revision ID: e5a1c3b7d902
Revises: e5a1c7b2d904
Create Date: 2026-12-18 12:00:00.000000

"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


# revision identifiers, used by Alembic.
revision = 'e5a1c3b7d902'
down_revision = 'e5a1c7b2d904'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table('credit_ledger',
    sa.Column('user_id', sa.UUID(), nullable=False),
    sa.Column('delta', sa.Integer(), nullable=False),
    sa.Column('balance_after', sa.Integer(), nullable=False),
    sa.Column('reason', sa.String(length=30), nullable=False),
    sa.Column('job_id', sa.UUID(), nullable=True),
    sa.Column('payment_id', sa.UUID(), nullable=True),
    sa.Column('actor_id', sa.UUID(), nullable=True),
    sa.Column('meta', postgresql.JSONB(astext_type=sa.Text()), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('clock_timestamp()'), nullable=False),
    sa.Column('id', sa.UUID(), server_default=sa.text('gen_random_uuid()'), nullable=False),
    sa.CheckConstraint('delta <> 0', name='ck_credit_ledger_delta_nonzero'),
    sa.ForeignKeyConstraint(['actor_id'], ['users.id'], ondelete='SET NULL'),
    sa.ForeignKeyConstraint(['job_id'], ['jobs.id'], ondelete='SET NULL'),
    sa.ForeignKeyConstraint(['payment_id'], ['payments.id'], ondelete='SET NULL'),
    sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_index('ix_credit_ledger_user_created', 'credit_ledger', ['user_id', 'created_at'], unique=False)
    op.create_index('uq_credit_ledger_job_reason', 'credit_ledger', ['job_id', 'reason'], unique=True,
                    postgresql_where=sa.text('job_id IS NOT NULL'))
    op.create_index('uq_credit_ledger_payment_purchase', 'credit_ledger', ['payment_id'], unique=True,
                    postgresql_where=sa.text("reason = 'purchase' AND payment_id IS NOT NULL"))

    # Credits already given must be explained by the ledger from day one, so that the
    # sum of a user's ledger rows equals users.credits. One opening row per user with credits.
    op.execute(
        """
        INSERT INTO credit_ledger (user_id, delta, balance_after, reason, meta)
        SELECT id, credits, credits, 'opening_balance', '{}'::jsonb
        FROM users
        WHERE credits > 0
        """
    )

    # A balance can never go below zero, whatever the application code does.
    op.create_check_constraint('ck_users_credits_nonneg', 'users', 'credits >= 0')


def downgrade():
    op.drop_constraint('ck_users_credits_nonneg', 'users', type_='check')
    op.drop_index('uq_credit_ledger_payment_purchase', table_name='credit_ledger',
                  postgresql_where=sa.text("reason = 'purchase' AND payment_id IS NOT NULL"))
    op.drop_index('uq_credit_ledger_job_reason', table_name='credit_ledger',
                  postgresql_where=sa.text('job_id IS NOT NULL'))
    op.drop_index('ix_credit_ledger_user_created', table_name='credit_ledger')
    op.drop_table('credit_ledger')
