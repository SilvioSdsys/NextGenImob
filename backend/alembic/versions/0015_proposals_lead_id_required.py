"""Proposals: lead_id obrigatório novamente.

Revision ID: 0015
Revises: 0014
Create Date: 2026-03-12
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "0015"
down_revision: Union[str, None] = "0014"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Remove propostas sem lead (não auditáveis / fora da regra de negócio)
    op.execute(sa.text("DELETE FROM proposals WHERE lead_id IS NULL"))
    op.alter_column(
        "proposals",
        "lead_id",
        existing_type=sa.Integer(),
        nullable=False,
    )


def downgrade() -> None:
    op.alter_column(
        "proposals",
        "lead_id",
        existing_type=sa.Integer(),
        nullable=True,
    )
