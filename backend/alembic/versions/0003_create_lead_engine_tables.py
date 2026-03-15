"""Create lead engine tables and new columns.

Revision ID: 0003
Revises: 0002
Create Date: 2025-03-11

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision: str = "0003"
down_revision: Union[str, None] = "0002"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _add_enum_value(enum_name: str, value: str) -> None:
    op.execute(f"ALTER TYPE {enum_name} ADD VALUE IF NOT EXISTS '{value}'")


def upgrade() -> None:
    # Novos valores em leadsourceenum (PostgreSQL 10+ ADD VALUE IF NOT EXISTS)
    for v in ("vivareal", "zapimoveis", "whatsapp", "indicacao", "outro"):
        try:
            op.execute(f"ALTER TYPE leadsourceenum ADD VALUE '{v}'")
        except Exception:
            pass

    # Colunas novas em leads
    op.add_column("leads", sa.Column("utm_source", sa.String(255), nullable=True))
    op.add_column("leads", sa.Column("utm_medium", sa.String(255), nullable=True))
    op.add_column("leads", sa.Column("utm_campaign", sa.String(255), nullable=True))
    op.add_column("leads", sa.Column("last_contact_at", sa.DateTime(timezone=True), nullable=True))

    # ENUM enrichment_status
    op.execute("""
        DO $$ BEGIN
            CREATE TYPE enrichmentstatusenum AS ENUM ('pending', 'processing', 'completed', 'failed');
        EXCEPTION WHEN duplicate_object THEN NULL;
        END $$;
    """)
    enrichment_enum = postgresql.ENUM("pending", "processing", "completed", "failed", name="enrichmentstatusenum", create_type=False)
    op.add_column(
        "leads",
        sa.Column("enrichment_status", enrichment_enum, server_default="pending"),
    )

    # lead_interactions: transcription_text
    op.add_column("lead_interactions", sa.Column("transcription_text", sa.Text(), nullable=True))

    # roulette_configs
    op.execute("""
        DO $$ BEGIN
            CREATE TYPE distributionmodeenum AS ENUM ('round_robin', 'performance', 'availability', 'specialty');
        EXCEPTION WHEN duplicate_object THEN NULL;
        END $$;
    """)
    op.create_table(
        "roulette_configs",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("tenant_id", sa.Integer(), nullable=False),
        sa.Column("development_id", sa.Integer(), nullable=False),
        sa.Column("brokers", postgresql.JSONB(), nullable=False, server_default="[]"),
        sa.Column("timeout_seconds", sa.Integer(), server_default="120"),
        sa.Column("distribution_mode", postgresql.ENUM("round_robin", "performance", "availability", "specialty", name="distributionmodeenum", create_type=False), server_default="round_robin"),
        sa.Column("is_active", sa.Boolean(), server_default="true"),
        sa.Column("working_hours_start", sa.Time(), nullable=True),
        sa.Column("working_hours_end", sa.Time(), nullable=True),
        sa.Column("weekend_active", sa.Boolean(), server_default="false"),
        sa.Column("created_by", sa.Integer(), nullable=True),
        sa.Column("updated_by", sa.Integer(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("NOW()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("NOW()")),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["development_id"], ["developments.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_roulette_configs_tenant_id", "roulette_configs", ["tenant_id"])
    op.create_unique_constraint("uq_roulette_configs_tenant_development", "roulette_configs", ["tenant_id", "development_id"])

    # roulette_assignments
    op.execute("""
        DO $$ BEGIN
            CREATE TYPE assignmentstatusenum AS ENUM ('pending', 'accepted', 'rejected', 'expired');
        EXCEPTION WHEN duplicate_object THEN NULL;
        END $$;
    """)
    op.create_table(
        "roulette_assignments",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("tenant_id", sa.Integer(), nullable=False),
        sa.Column("lead_id", sa.BigInteger(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("assigned_at", sa.DateTime(timezone=True), server_default=sa.text("NOW()")),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("responded_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("status", postgresql.ENUM("pending", "accepted", "rejected", "expired", name="assignmentstatusenum", create_type=False), server_default="pending"),
        sa.Column("rejection_reason", sa.String(255), nullable=True),
        sa.Column("attempt_number", sa.Integer(), server_default="1"),
        sa.Column("celery_task_id", sa.String(255), nullable=True),
        sa.ForeignKeyConstraint(["lead_id"], ["leads.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_roulette_assignments_tenant_id", "roulette_assignments", ["tenant_id"])

    # notifications
    op.execute("""
        DO $$ BEGIN
            CREATE TYPE notificationchannelenum AS ENUM ('push', 'email', 'whatsapp', 'in_app');
        EXCEPTION WHEN duplicate_object THEN NULL;
        END $$;
    """)
    op.execute("""
        DO $$ BEGIN
            CREATE TYPE notificationstatusenum AS ENUM ('pending', 'sent', 'delivered', 'read', 'failed');
        EXCEPTION WHEN duplicate_object THEN NULL;
        END $$;
    """)
    op.create_table(
        "notifications",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("tenant_id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("channel", postgresql.ENUM("push", "email", "whatsapp", "in_app", name="notificationchannelenum", create_type=False), nullable=False),
        sa.Column("status", postgresql.ENUM("pending", "sent", "delivered", "read", "failed", name="notificationstatusenum", create_type=False), server_default="pending"),
        sa.Column("title", sa.String(255), nullable=True),
        sa.Column("body", sa.Text(), nullable=True),
        sa.Column("data", postgresql.JSONB(), nullable=True),
        sa.Column("read_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_by", sa.Integer(), nullable=True),
        sa.Column("updated_by", sa.Integer(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("NOW()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("NOW()")),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_notifications_tenant_id", "notifications", ["tenant_id"])
    op.create_index("ix_notifications_user_id", "notifications", ["user_id"])

    # user_push_tokens
    op.execute("""
        DO $$ BEGIN
            CREATE TYPE platformenum AS ENUM ('ios', 'android', 'web');
        EXCEPTION WHEN duplicate_object THEN NULL;
        END $$;
    """)
    op.create_table(
        "user_push_tokens",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("tenant_id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("platform", postgresql.ENUM("ios", "android", "web", name="platformenum", create_type=False), nullable=False),
        sa.Column("token", sa.String(500), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("NOW()")),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_user_push_tokens_tenant_id", "user_push_tokens", ["tenant_id"])
    op.create_index("ix_user_push_tokens_user_id", "user_push_tokens", ["user_id"])
    op.create_unique_constraint("uq_user_push_tokens_token", "user_push_tokens", ["token"])


def downgrade() -> None:
    op.drop_table("user_push_tokens")
    op.execute("DROP TYPE IF EXISTS platformenum")
    op.drop_table("notifications")
    op.execute("DROP TYPE IF EXISTS notificationstatusenum")
    op.execute("DROP TYPE IF EXISTS notificationchannelenum")
    op.drop_table("roulette_assignments")
    op.execute("DROP TYPE IF EXISTS assignmentstatusenum")
    op.drop_table("roulette_configs")
    op.execute("DROP TYPE IF EXISTS distributionmodeenum")
    op.drop_column("lead_interactions", "transcription_text")
    op.drop_column("leads", "enrichment_status")
    op.execute("DROP TYPE IF EXISTS enrichmentstatusenum")
    op.drop_column("leads", "last_contact_at")
    op.drop_column("leads", "utm_campaign")
    op.drop_column("leads", "utm_medium")
    op.drop_column("leads", "utm_source")
