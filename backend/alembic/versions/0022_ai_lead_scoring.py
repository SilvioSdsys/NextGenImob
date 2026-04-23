"""AI lead scoring tables (AILeadScore, AIModel).

Revision ID: 0022
Revises: 0021
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision = "0022"
down_revision = "0021"
branch_labels = None
depends_on = None


def upgrade() -> None:
    lead_temp = postgresql.ENUM(
        "cold",
        "warm",
        "hot",
        "urgent",
        name="leadscorelabelenum",
        create_type=False,
    )

    op.create_table(
        "ai_lead_scores",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("tenant_id", sa.Integer(), nullable=False),
        sa.Column("lead_id", sa.BigInteger(), nullable=False),
        sa.Column("score", sa.Float(), nullable=False),
        sa.Column("temperature", lead_temp, nullable=False),
        sa.Column("feature_vector", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("model_version", sa.String(length=50), nullable=True),
        sa.Column("scored_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["lead_id"], ["leads.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("lead_id"),
    )
    op.create_index("idx_ai_lead_scores_tenant", "ai_lead_scores", ["tenant_id"])
    op.create_index("idx_ai_lead_scores_temperature", "ai_lead_scores", ["tenant_id", "temperature"])

    op.create_table(
        "ai_models",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("tenant_id", sa.Integer(), nullable=False),
        sa.Column("model_type", sa.String(length=50), nullable=False),
        sa.Column("version", sa.String(length=50), nullable=False),
        sa.Column("s3_key", sa.String(length=500), nullable=True),
        sa.Column("local_path", sa.String(length=500), nullable=True),
        sa.Column("accuracy", sa.Float(), nullable=True),
        sa.Column("trained_on_count", sa.Integer(), nullable=True),
        sa.Column("is_active", sa.Boolean(), server_default="false", nullable=False),
        sa.Column("training_log", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("tenant_id", "model_type", "version", name="uq_ai_models_tenant_type_version"),
    )
    op.create_index("ix_ai_models_tenant_id", "ai_models", ["tenant_id"])
    op.create_index(
        "idx_ai_models_tenant_active",
        "ai_models",
        ["tenant_id", "model_type"],
        postgresql_where=sa.text("is_active = true"),
    )


def downgrade() -> None:
    op.drop_index("idx_ai_models_tenant_active", table_name="ai_models")
    op.drop_index("ix_ai_models_tenant_id", table_name="ai_models")
    op.drop_table("ai_models")
    op.drop_index("idx_ai_lead_scores_temperature", table_name="ai_lead_scores")
    op.drop_index("idx_ai_lead_scores_tenant", table_name="ai_lead_scores")
    op.drop_table("ai_lead_scores")
