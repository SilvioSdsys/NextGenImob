"""Create proposals table.

Revision ID: 0009
Revises: 0008
Create Date: 2026-03-17

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import ENUM, JSONB


revision: str = "0009"
down_revision: Union[str, None] = "0008"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute("""
        DO $$ BEGIN
            CREATE TYPE proposal_status_enum AS ENUM
            ('draft', 'pending_approval', 'approved', 'rejected', 'cancelled', 'won');
        EXCEPTION
            WHEN duplicate_object THEN NULL;
        END $$;
    """)
    proposal_status_enum = ENUM(
        "draft", "pending_approval", "approved", "rejected", "cancelled", "won",
        name="proposal_status_enum",
        create_type=False,
    )
    op.create_table(
        "proposals",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("tenant_id", sa.Integer(), nullable=False),
        sa.Column("lead_id", sa.Integer(), nullable=False),
        sa.Column("unit_id", sa.Integer(), sa.ForeignKey("units.id", ondelete="CASCADE"), nullable=False),
        sa.Column("broker_id", sa.Integer(), nullable=False),
        sa.Column("entry_value", sa.Numeric(15, 2), nullable=False),
        sa.Column("entry_percent", sa.Numeric(5, 2), nullable=False),
        sa.Column("monthly_installments", sa.Integer(), nullable=False),
        sa.Column("monthly_value", sa.Numeric(15, 2), nullable=False),
        sa.Column("balloon_schedule", JSONB, server_default="[]"),
        sa.Column("keys_value", sa.Numeric(15, 2), nullable=True),
        sa.Column("total_value", sa.Numeric(15, 2), nullable=False),
        sa.Column("discount_value", sa.Numeric(15, 2), nullable=False, server_default="0"),
        sa.Column("discount_percent", sa.Numeric(5, 2), nullable=False, server_default="0"),
        sa.Column("status", proposal_status_enum, nullable=False, server_default="draft"),
        sa.Column("approved_by", sa.Integer(), nullable=True),
        sa.Column("approved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("rejection_reason", sa.Text(), nullable=True),
        sa.Column("pdf_url", sa.Text(), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("pending_approval_celery_task_id", sa.String(255), nullable=True),
        sa.Column("created_by", sa.Integer(), nullable=True),
        sa.Column("updated_by", sa.Integer(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_proposals_tenant_id", "proposals", ["tenant_id"])
    op.create_index("ix_proposals_unit_id", "proposals", ["unit_id"])
    op.create_index("ix_proposals_lead_id", "proposals", ["lead_id"])
    op.create_index("ix_proposals_status", "proposals", ["status"])


def downgrade() -> None:
    op.drop_table("proposals")
    op.execute("DROP TYPE IF EXISTS proposal_status_enum")
