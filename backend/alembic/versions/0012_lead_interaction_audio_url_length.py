"""Widen lead_interactions.audio_url for S3 keys / URLs (Prompt 1-F Bloco C).

Revision ID: 0012
Revises: 0011
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0012"
down_revision: Union[str, None] = "0011"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.alter_column(
        "lead_interactions",
        "audio_url",
        existing_type=sa.String(500),
        type_=sa.String(2048),
        existing_nullable=True,
    )


def downgrade() -> None:
    op.alter_column(
        "lead_interactions",
        "audio_url",
        existing_type=sa.String(2048),
        type_=sa.String(500),
        existing_nullable=True,
    )
