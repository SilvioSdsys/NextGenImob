"""Create audit_logs_imob table.

Revision ID: 0006
Revises: 0005
Create Date: 2025-03-12

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB


revision: str = "0006"
down_revision: Union[str, None] = "0005"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "audit_logs_imob",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("tenant_id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=True),
        sa.Column("action", sa.String(100), nullable=False),
        sa.Column("result", sa.String(50), nullable=True),
        sa.Column("lead_id", sa.BigInteger(), nullable=True),
        sa.Column("ip_address", sa.String(45), nullable=True),
        sa.Column("user_agent", sa.String(500), nullable=True),
        sa.Column("extra", JSONB(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("idx_audit_tenant_action", "audit_logs_imob", ["tenant_id", "action"])
    op.create_index("idx_audit_lead", "audit_logs_imob", ["lead_id"])
    op.create_index(op.f("ix_audit_logs_imob_tenant_id"), "audit_logs_imob", ["tenant_id"])


def downgrade() -> None:
    op.drop_index(op.f("ix_audit_logs_imob_tenant_id"), table_name="audit_logs_imob")
    op.drop_index("idx_audit_lead", table_name="audit_logs_imob")
    op.drop_index("idx_audit_tenant_action", table_name="audit_logs_imob")
    op.drop_table("audit_logs_imob")
