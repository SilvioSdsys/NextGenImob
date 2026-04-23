"""ERP tenant configs + sync logs (Prompt 7-A).

Revision ID: 0024
Revises: 0023
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision = "0024"
down_revision = "0023"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        """
        DO $$ BEGIN
            CREATE TYPE erp_type_enum AS ENUM ('sienge', 'omie', 'sap', 'generic');
        EXCEPTION
            WHEN duplicate_object THEN null;
        END $$;
        """
    )
    op.execute(
        """
        DO $$ BEGIN
            CREATE TYPE erp_sync_status_enum AS ENUM ('pending', 'success', 'failed', 'retrying');
        EXCEPTION
            WHEN duplicate_object THEN null;
        END $$;
        """
    )

    _erp = postgresql.ENUM(
        "sienge", "omie", "sap", "generic", name="erp_type_enum", create_type=False
    )
    _st = postgresql.ENUM(
        "pending", "success", "failed", "retrying", name="erp_sync_status_enum", create_type=False
    )

    op.create_table(
        "tenant_erp_configs",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("tenant_id", sa.Integer(), nullable=False),
        sa.Column("erp_type", _erp, nullable=False),
        sa.Column("name", sa.String(length=100), nullable=False),
        sa.Column("webhook_url", sa.String(length=500), nullable=True),
        sa.Column("webhook_secret", sa.Text(), nullable=True),
        sa.Column("api_key", sa.Text(), nullable=True),
        sa.Column("api_base_url", sa.String(length=500), nullable=True),
        sa.Column("is_active", sa.Boolean(), server_default="true", nullable=False),
        sa.Column("sync_on_sale", sa.Boolean(), server_default="true", nullable=False),
        sa.Column("sync_on_cancel", sa.Boolean(), server_default="false", nullable=False),
        sa.Column("inbound_secret", sa.Text(), nullable=True),
        sa.Column("erp_config", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("created_by", sa.Integer(), nullable=True),
        sa.Column("updated_by", sa.Integer(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("idx_tenant_erp_configs_tenant", "tenant_erp_configs", ["tenant_id"], unique=False)
    op.create_index(
        "idx_tenant_erp_configs_tenant_active",
        "tenant_erp_configs",
        ["tenant_id"],
        unique=False,
        postgresql_where=sa.text("is_active = true"),
    )

    op.create_table(
        "erp_sync_logs",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("tenant_id", sa.Integer(), nullable=False),
        sa.Column("erp_config_id", sa.Integer(), nullable=False),
        sa.Column("customer_id", sa.Integer(), nullable=True),
        sa.Column("contract_id", sa.Integer(), nullable=True),
        sa.Column("event_type", sa.String(length=50), nullable=False),
        sa.Column("status", _st, server_default="pending", nullable=False),
        sa.Column("attempt_number", sa.Integer(), server_default="1", nullable=False),
        sa.Column("payload_sent", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("response_status", sa.Integer(), nullable=True),
        sa.Column("response_body", sa.Text(), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("duration_ms", sa.Integer(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "idx_erp_sync_logs_tenant_status",
        "erp_sync_logs",
        ["tenant_id", "status", "created_at"],
        unique=False,
    )
    op.create_index("idx_erp_sync_logs_contract", "erp_sync_logs", ["contract_id"], unique=False)
    op.create_index(
        "idx_erp_sync_logs_failed",
        "erp_sync_logs",
        ["tenant_id", "status"],
        unique=False,
        postgresql_where=sa.text("status = 'failed'"),
    )


def downgrade() -> None:
    op.drop_index("idx_erp_sync_logs_failed", table_name="erp_sync_logs")
    op.drop_index("idx_erp_sync_logs_contract", table_name="erp_sync_logs")
    op.drop_index("idx_erp_sync_logs_tenant_status", table_name="erp_sync_logs")
    op.drop_table("erp_sync_logs")
    op.drop_index("idx_tenant_erp_configs_tenant_active", table_name="tenant_erp_configs")
    op.drop_index("idx_tenant_erp_configs_tenant", table_name="tenant_erp_configs")
    op.drop_table("tenant_erp_configs")
    op.execute("DROP TYPE IF EXISTS erp_sync_status_enum")
    op.execute("DROP TYPE IF EXISTS erp_type_enum")
