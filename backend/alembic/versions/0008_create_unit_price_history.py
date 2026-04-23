"""Create unit_price_history table.

Revision ID: 0008
Revises: 0007
Create Date: 2026-03-17

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "0008"
down_revision: Union[str, None] = "0007"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "unit_price_history",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("unit_id", sa.Integer(), sa.ForeignKey("units.id", ondelete="CASCADE"), nullable=False),
        sa.Column("tenant_id", sa.Integer(), nullable=False),
        sa.Column("old_price", sa.Numeric(15, 2), nullable=False),
        sa.Column("new_price", sa.Numeric(15, 2), nullable=False),
        sa.Column("change_reason", sa.Text(), nullable=False),
        sa.Column("changed_by", sa.Integer(), nullable=False),
        sa.Column("changed_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_unit_price_history_unit_id", "unit_price_history", ["unit_id"])
    op.create_index("ix_unit_price_history_tenant_id", "unit_price_history", ["tenant_id"])


def downgrade() -> None:
    op.drop_index("ix_unit_price_history_tenant_id", table_name="unit_price_history")
    op.drop_index("ix_unit_price_history_unit_id", table_name="unit_price_history")
    op.drop_table("unit_price_history")
