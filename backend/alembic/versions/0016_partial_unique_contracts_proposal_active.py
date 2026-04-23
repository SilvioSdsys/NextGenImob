"""Partial unique constraint for active contracts.

Revision ID: 0016
Revises: 0015
Create Date: 2026-03-20
"""

from alembic import op


# revision identifiers, used by Alembic.
revision = "0016"
down_revision = "0015"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Remove unique constraint that prevented soft-cancelled contracts.
    op.execute(
        "ALTER TABLE contracts DROP CONSTRAINT IF EXISTS uq_contracts_proposal_id"
    )

    # Enforce: only one non-cancelled, not-deleted contract per proposal.
    # Allows creating a new contract after cancelling the previous one.
    op.execute(
        """
        DO $$
        BEGIN
            CREATE UNIQUE INDEX uq_contracts_proposal_active
            ON contracts (proposal_id)
            WHERE deleted_at IS NULL AND status != 'cancelled';
        EXCEPTION WHEN duplicate_object THEN NULL;
        END $$;
        """
    )


def downgrade() -> None:
    op.execute("DROP INDEX IF EXISTS uq_contracts_proposal_active")

    # Restore previous behavior (one contract per proposal, regardless of status).
    op.create_unique_constraint(
        "uq_contracts_proposal_id",
        "contracts",
        ["proposal_id"],
    )

