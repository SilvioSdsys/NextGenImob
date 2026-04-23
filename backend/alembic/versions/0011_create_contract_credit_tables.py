"""Create contract, customer and credit_check tables.

Revision ID: 0011
Revises: 0010
Create Date: 2026-03-20

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import ENUM, JSONB


revision: str = "0011"
down_revision: Union[str, None] = "0010"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute("""
        DO $$ BEGIN
            CREATE TYPE contract_status_enum AS ENUM (
                'draft', 'sent_for_signature', 'partially_signed',
                'fully_signed', 'cancelled'
            );
        EXCEPTION WHEN duplicate_object THEN NULL; END $$;
    """)
    op.execute("""
        DO $$ BEGIN
            CREATE TYPE credit_risk_enum AS ENUM ('low', 'medium', 'high', 'very_high');
        EXCEPTION WHEN duplicate_object THEN NULL; END $$;
    """)
    op.execute("""
        DO $$ BEGIN
            CREATE TYPE credit_check_status_enum AS ENUM (
                'pending', 'processing', 'done', 'failed'
            );
        EXCEPTION WHEN duplicate_object THEN NULL; END $$;
    """)

    contract_status = ENUM(
        "draft", "sent_for_signature", "partially_signed",
        "fully_signed", "cancelled",
        name="contract_status_enum", create_type=False,
    )
    credit_risk = ENUM("low", "medium", "high", "very_high", name="credit_risk_enum", create_type=False)
    credit_check_status = ENUM("pending", "processing", "done", "failed", name="credit_check_status_enum", create_type=False)

    op.create_table(
        "contracts",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("tenant_id", sa.Integer(), nullable=False),
        sa.Column("proposal_id", sa.Integer(), sa.ForeignKey("proposals.id", ondelete="CASCADE"), nullable=False),
        sa.Column("lead_id", sa.Integer(), nullable=False),
        sa.Column("unit_id", sa.Integer(), nullable=False),
        sa.Column("status", contract_status, nullable=False, server_default="draft"),
        sa.Column("s3_key", sa.Text(), nullable=True),
        sa.Column("pdf_hash", sa.String(64), nullable=True),
        sa.Column("template_id", sa.Integer(), nullable=True),
        sa.Column("signatories", JSONB, nullable=False, server_default="[]"),
        sa.Column("clicksign_envelope_id", sa.String(255), nullable=True),
        sa.Column("sent_for_signature_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("fully_signed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("cancelled_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("cancellation_reason", sa.Text(), nullable=True),
        sa.Column("credit_risk_override", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column("credit_risk_override_by", sa.Integer(), nullable=True),
        sa.Column("credit_risk_override_reason", sa.Text(), nullable=True),
        sa.Column("created_by", sa.Integer(), nullable=True),
        sa.Column("updated_by", sa.Integer(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("proposal_id", name="uq_contracts_proposal_id"),
    )
    op.create_index("ix_contracts_tenant_id", "contracts", ["tenant_id"])
    op.create_index("ix_contracts_lead_id", "contracts", ["lead_id"])
    op.create_index("ix_contracts_clicksign_envelope_id", "contracts", ["clicksign_envelope_id"])

    op.create_table(
        "customers",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("tenant_id", sa.Integer(), nullable=False),
        sa.Column("lead_id", sa.Integer(), nullable=False),
        sa.Column("contract_id", sa.Integer(), sa.ForeignKey("contracts.id", ondelete="CASCADE"), nullable=False),
        sa.Column("portal_access_token", sa.String(255), nullable=True),
        sa.Column("welcome_email_sent_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("erp_webhook_sent_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("erp_webhook_response", JSONB, nullable=True),
        sa.Column("created_by", sa.Integer(), nullable=True),
        sa.Column("updated_by", sa.Integer(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("lead_id", name="uq_customers_lead_id"),
        sa.UniqueConstraint("contract_id", name="uq_customers_contract_id"),
    )
    op.create_index("ix_customers_tenant_id", "customers", ["tenant_id"])

    op.create_table(
        "credit_checks",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("tenant_id", sa.Integer(), nullable=False),
        sa.Column("lead_id", sa.Integer(), nullable=False),
        sa.Column("proposal_id", sa.Integer(), sa.ForeignKey("proposals.id", ondelete="CASCADE"), nullable=False),
        sa.Column("cpf_encrypted", sa.Text(), nullable=False),
        sa.Column("score", sa.Integer(), nullable=True),
        sa.Column("risk_label", credit_risk, nullable=True),
        sa.Column("serasa_response", JSONB, nullable=True),
        sa.Column("status", credit_check_status, nullable=False, server_default="pending"),
        sa.Column("credits_consumed", sa.Integer(), nullable=False, server_default="5"),
        sa.Column("consulted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("created_by", sa.Integer(), nullable=True),
        sa.Column("updated_by", sa.Integer(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_credit_checks_proposal_id", "credit_checks", ["proposal_id"])
    op.create_index("ix_credit_checks_lead_id", "credit_checks", ["lead_id"])


def downgrade() -> None:
    op.drop_table("credit_checks")
    op.drop_table("customers")
    op.drop_table("contracts")
    op.execute("DROP TYPE IF EXISTS credit_check_status_enum")
    op.execute("DROP TYPE IF EXISTS credit_risk_enum")
    op.execute("DROP TYPE IF EXISTS contract_status_enum")
