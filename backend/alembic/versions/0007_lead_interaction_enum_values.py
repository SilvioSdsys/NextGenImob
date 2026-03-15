"""Add stage_change and completed to lead_interaction enums.

Revision ID: 0007
Revises: 0006
Create Date: 2025-03-12

"""
from typing import Sequence, Union

from alembic import op


revision: str = "0007"
down_revision: Union[str, None] = "0006"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # interactionchannelenum: adicionar stage_change (usado ao mudar stage do lead)
    op.execute("ALTER TYPE interactionchannelenum ADD VALUE IF NOT EXISTS 'stage_change'")
    # transcriptionstatusenum: adicionar completed (modelo usa completed; banco tinha só done)
    op.execute("ALTER TYPE transcriptionstatusenum ADD VALUE IF NOT EXISTS 'completed'")


def downgrade() -> None:
    # PostgreSQL não permite remover valor de ENUM; downgrade é no-op para ADD VALUE
    pass
