"""Sentiment alerts + attendance audits (Prompt 6-B).

Revision ID: 0023
Revises: 0022
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision = "0023"
down_revision = "0022"
branch_labels = None
depends_on = None

_SENTIMENT_PG = postgresql.ENUM(
    "very_positive",
    "positive",
    "neutral",
    "negative",
    "very_negative",
    name="sentiment_enum",
    create_type=False,
)


def upgrade() -> None:
    op.execute(
        """
        DO $$ BEGIN
            CREATE TYPE sentiment_enum AS ENUM (
                'very_positive', 'positive', 'neutral', 'negative', 'very_negative'
            );
        EXCEPTION
            WHEN duplicate_object THEN null;
        END $$;
        """
    )

    op.create_table(
        "sentiment_alerts",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("tenant_id", sa.Integer(), nullable=False),
        sa.Column("lead_id", sa.BigInteger(), nullable=False),
        sa.Column("interaction_id", sa.BigInteger(), nullable=False),
        sa.Column("sentiment", _SENTIMENT_PG, nullable=False),
        sa.Column("confidence", sa.Float(), nullable=False),
        sa.Column("summary", sa.Text(), nullable=True),
        sa.Column("detected_signals", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("alert_sent", sa.Boolean(), server_default="false", nullable=False),
        sa.Column("alert_sent_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("raw_response", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["interaction_id"], ["lead_interactions.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["lead_id"], ["leads.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("interaction_id", name="uq_sentiment_alerts_interaction_id"),
    )
    op.create_index("idx_sentiment_alerts_tenant", "sentiment_alerts", ["tenant_id"])
    op.create_index("idx_sentiment_alerts_lead", "sentiment_alerts", ["tenant_id", "lead_id"])
    op.create_index(
        "idx_sentiment_alerts_negative",
        "sentiment_alerts",
        ["tenant_id", "sentiment"],
        postgresql_where=sa.text("sentiment IN ('negative', 'very_negative')"),
    )

    op.create_table(
        "attendance_audits",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("tenant_id", sa.Integer(), nullable=False),
        sa.Column("lead_id", sa.BigInteger(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("interaction_id", sa.BigInteger(), nullable=False),
        sa.Column("overall_score", sa.Float(), nullable=False),
        sa.Column("score_greeting", sa.Float(), nullable=True),
        sa.Column("score_qualification", sa.Float(), nullable=True),
        sa.Column("score_pitch", sa.Float(), nullable=True),
        sa.Column("score_objection", sa.Float(), nullable=True),
        sa.Column("score_next_step", sa.Float(), nullable=True),
        sa.Column("feedback", sa.Text(), nullable=True),
        sa.Column("improvement_tips", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("raw_response", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["interaction_id"], ["lead_interactions.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["lead_id"], ["leads.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("interaction_id", name="uq_attendance_audits_interaction_id"),
    )
    op.create_index("idx_attendance_audits_tenant", "attendance_audits", ["tenant_id"])
    op.create_index("idx_attendance_audits_user", "attendance_audits", ["tenant_id", "user_id"])
    op.create_index("idx_attendance_audits_score", "attendance_audits", ["tenant_id", "overall_score"])


def downgrade() -> None:
    op.drop_index("idx_attendance_audits_score", table_name="attendance_audits")
    op.drop_index("idx_attendance_audits_user", table_name="attendance_audits")
    op.drop_index("idx_attendance_audits_tenant", table_name="attendance_audits")
    op.drop_table("attendance_audits")

    op.drop_index("idx_sentiment_alerts_negative", table_name="sentiment_alerts")
    op.drop_index("idx_sentiment_alerts_lead", table_name="sentiment_alerts")
    op.drop_index("idx_sentiment_alerts_tenant", table_name="sentiment_alerts")
    op.drop_table("sentiment_alerts")

    op.execute("DROP TYPE IF EXISTS sentiment_enum")
