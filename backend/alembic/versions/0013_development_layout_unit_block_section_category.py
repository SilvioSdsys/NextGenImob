"""add layout_type, block, section, category (multi-tipologia espelho)

Revision ID: 0013
Revises: 0012
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0013"
down_revision: Union[str, None] = "0012"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "developments",
        sa.Column(
            "layout_type",
            sa.String(length=20),
            nullable=False,
            server_default="vertical",
            comment="vertical | horizontal | mixed",
        ),
    )
    op.add_column(
        "units",
        sa.Column("block", sa.String(length=50), nullable=True),
    )
    op.add_column(
        "units",
        sa.Column("section", sa.String(length=50), nullable=True),
    )
    op.add_column(
        "units",
        sa.Column(
            "category",
            sa.String(length=20),
            nullable=False,
            server_default="apartment",
            comment="apartment | house | lot | commercial | penthouse",
        ),
    )


def downgrade() -> None:
    op.drop_column("units", "category")
    op.drop_column("units", "section")
    op.drop_column("units", "block")
    op.drop_column("developments", "layout_type")
