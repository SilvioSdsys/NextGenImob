"""Make proposals.lead_id nullable.

Previously proposals were required to be linked to a lead. For the calculator
flow (and later matching), lead_id can be null.

Revision ID: 0014
Revises: 0013
Create Date: 2026-03-19
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "0014"
down_revision: Union[str, None] = "0013"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.alter_column(
        "proposals",
        "lead_id",
        existing_type=sa.Integer(),
        nullable=True,
    )


def downgrade() -> None:
    op.alter_column(
        "proposals",
        "lead_id",
        existing_type=sa.Integer(),
        nullable=False,
    )

