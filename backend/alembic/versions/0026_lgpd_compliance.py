"""LGPD: consent_logs, lgpd_requests (Prompt LGPD_Compliance).

Revision ID: 0026
Revises: 0025
"""

from alembic import op
import sqlalchemy as sa


revision = "0026"
down_revision = "0025"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "consent_logs",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("tenant_id", sa.Integer(), nullable=False),
        sa.Column("lead_id", sa.BigInteger(), nullable=True),
        sa.Column("customer_id", sa.Integer(), nullable=True),
        sa.Column("consent_type", sa.String(length=50), nullable=False),
        sa.Column("consent_text", sa.Text(), nullable=False),
        sa.Column("policy_version", sa.String(length=20), server_default="v1.0", nullable=False),
        sa.Column("ip_address", sa.String(length=45), nullable=True),
        sa.Column("user_agent", sa.Text(), nullable=True),
        sa.Column("source", sa.String(length=100), nullable=True),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("idx_consent_logs_tenant", "consent_logs", ["tenant_id", "created_at"])
    op.create_index(
        "idx_consent_logs_lead",
        "consent_logs",
        ["lead_id"],
        unique=False,
        postgresql_where=sa.text("lead_id IS NOT NULL"),
    )

    op.create_table(
        "lgpd_requests",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("tenant_id", sa.Integer(), nullable=False),
        sa.Column("lead_id", sa.BigInteger(), nullable=True),
        sa.Column("customer_id", sa.Integer(), nullable=True),
        sa.Column("request_type", sa.String(length=50), nullable=False),
        sa.Column("status", sa.String(length=20), server_default="pending", nullable=False),
        sa.Column("requested_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("requester_email", sa.String(length=255), nullable=True),
        sa.Column("rejection_reason", sa.Text(), nullable=True),
        sa.Column("report_s3_key", sa.String(length=500), nullable=True),
        sa.Column("processed_by", sa.Integer(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("idx_lgpd_requests_tenant", "lgpd_requests", ["tenant_id", "status"], unique=False)
    op.create_index(
        "idx_lgpd_requests_lead",
        "lgpd_requests",
        ["lead_id"],
        unique=False,
        postgresql_where=sa.text("lead_id IS NOT NULL"),
    )


def downgrade() -> None:
    op.drop_index("idx_lgpd_requests_lead", table_name="lgpd_requests")
    op.drop_index("idx_lgpd_requests_tenant", table_name="lgpd_requests")
    op.drop_table("lgpd_requests")
    op.drop_index("idx_consent_logs_lead", table_name="consent_logs")
    op.drop_index("idx_consent_logs_tenant", table_name="consent_logs")
    op.drop_table("consent_logs")
