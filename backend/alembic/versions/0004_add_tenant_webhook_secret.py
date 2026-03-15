"""Add webhook_secret to tenants.

Revision ID: 0004
Revises: 0003
Create Date: 2025-03-11

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "0004"
down_revision: Union[str, None] = "0003"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "tenants",
        sa.Column("webhook_secret", sa.String(255), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("tenants", "webhook_secret")
