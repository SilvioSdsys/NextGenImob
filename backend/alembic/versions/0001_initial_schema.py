"""initial_schema: tenants, developments, units, leads, lead_interactions.

Revision ID: 0001
Revises:
Create Date: 2025-03-11

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "0001"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _create_enum_if_not_exists(name: str, values: list[str]) -> None:
    """Cria tipo ENUM no PostgreSQL apenas se não existir (evita DuplicateObject)."""
    vals = ", ".join(repr(v) for v in values)
    op.execute(
        f"""
        DO $$ BEGIN
            CREATE TYPE {name} AS ENUM ({vals});
        EXCEPTION
            WHEN duplicate_object THEN NULL;
        END $$;
        """
    )


def upgrade() -> None:
    # Função para atualizar updated_at
    op.execute("""
        CREATE OR REPLACE FUNCTION set_updated_at_column()
        RETURNS TRIGGER AS $$
        BEGIN
            NEW.updated_at = NOW();
            RETURN NEW;
        END;
        $$ LANGUAGE plpgsql;
    """)

    # ── tenants ─────────────────────────────────────────────────────────
    _create_enum_if_not_exists("planenum", ["starter", "professional", "enterprise"])
    plan_enum = postgresql.ENUM("starter", "professional", "enterprise", name="planenum", create_type=False)
    op.create_table(
        "tenants",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("slug", sa.String(100), nullable=False),
        sa.Column("plan", plan_enum, server_default="starter"),
        sa.Column("is_active", sa.Boolean(), server_default="true"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("NOW()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("NOW()")),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_tenants_slug", "tenants", ["slug"], unique=True)

    # ── developments ────────────────────────────────────────────────────
    _create_enum_if_not_exists(
        "developmentstatusenum",
        ["planning", "pre_launch", "launched", "construction", "delivered"],
    )
    dev_status_enum = postgresql.ENUM(
        "planning", "pre_launch", "launched", "construction", "delivered",
        name="developmentstatusenum", create_type=False
    )
    op.create_table(
        "developments",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("tenant_id", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("address", sa.String(500), nullable=False),
        sa.Column("city", sa.String(100), nullable=False),
        sa.Column("state", sa.String(2), nullable=False),
        sa.Column("status", dev_status_enum, server_default="planning"),
        sa.Column("launch_date", sa.Date(), nullable=True),
        sa.Column("delivery_date", sa.Date(), nullable=True),
        sa.Column("total_units", sa.Integer(), server_default="0"),
        sa.Column("floor_plan_image_url", sa.Text(), nullable=True),
        sa.Column("cover_image_url", sa.Text(), nullable=True),
        sa.Column("min_entry_percent", sa.Numeric(5, 2), server_default="20.00"),
        sa.Column("max_discount_percent", sa.Numeric(5, 2), server_default="5.00"),
        sa.Column("created_by", sa.Integer(), nullable=True),
        sa.Column("updated_by", sa.Integer(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("NOW()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("NOW()")),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["tenant_id"], ["tenants.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_developments_tenant_id", "developments", ["tenant_id"])
    op.create_index("ix_developments_tenant_id_status", "developments", ["tenant_id", "status"])
    op.create_index("ix_developments_tenant_id_deleted_at", "developments", ["tenant_id", "deleted_at"])
    op.execute("""
        CREATE TRIGGER set_updated_at_developments
        BEFORE UPDATE ON developments FOR EACH ROW
        EXECUTE FUNCTION set_updated_at_column();
    """)

    # ── units ────────────────────────────────────────────────────────────
    _create_enum_if_not_exists(
        "unittypeenum",
        ["studio", "1br", "2br", "3br", "4br", "penthouse", "commercial"],
    )
    _create_enum_if_not_exists(
        "unitstatusenum",
        ["available", "reserved", "sold", "blocked"],
    )
    unit_type_enum = postgresql.ENUM(
        "studio", "1br", "2br", "3br", "4br", "penthouse", "commercial",
        name="unittypeenum", create_type=False
    )
    unit_status_enum = postgresql.ENUM(
        "available", "reserved", "sold", "blocked",
        name="unitstatusenum", create_type=False
    )
    op.create_table(
        "units",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("tenant_id", sa.Integer(), nullable=False),
        sa.Column("development_id", sa.Integer(), nullable=False),
        sa.Column("floor", sa.Integer(), nullable=False),
        sa.Column("unit_number", sa.String(20), nullable=False),
        sa.Column("type", unit_type_enum, nullable=False),
        sa.Column("area_m2", sa.Numeric(8, 2), nullable=False),
        sa.Column("base_price", sa.Numeric(15, 2), nullable=False),
        sa.Column("current_price", sa.Numeric(15, 2), nullable=False),
        sa.Column("status", unit_status_enum, server_default="available"),
        sa.Column("reserved_until", sa.DateTime(timezone=True), nullable=True),
        sa.Column("reserved_by", sa.Integer(), nullable=True),
        sa.Column("floor_plan_x", sa.Integer(), nullable=True),
        sa.Column("floor_plan_y", sa.Integer(), nullable=True),
        sa.Column("floor_plan_width", sa.Integer(), nullable=True),
        sa.Column("floor_plan_height", sa.Integer(), nullable=True),
        sa.Column("created_by", sa.Integer(), nullable=True),
        sa.Column("updated_by", sa.Integer(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("NOW()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("NOW()")),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["development_id"], ["developments.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["tenant_id"], ["tenants.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_units_tenant_id", "units", ["tenant_id"])
    op.create_index("ix_units_tenant_id_development_id_status", "units", ["tenant_id", "development_id", "status"])
    op.create_unique_constraint("uq_units_development_id_unit_number", "units", ["development_id", "unit_number"])
    op.execute("""
        CREATE TRIGGER set_updated_at_units
        BEFORE UPDATE ON units FOR EACH ROW
        EXECUTE FUNCTION set_updated_at_column();
    """)

    # ── leads ────────────────────────────────────────────────────────────
    _create_enum_if_not_exists(
        "leadsourceenum",
        ["facebook", "instagram", "google", "portal_zap", "portal_viva", "olx", "site", "manual", "referral"],
    )
    _create_enum_if_not_exists(
        "leadstageenum",
        ["new", "contacted", "qualified", "visit_scheduled", "visiting", "proposal", "negotiating", "won", "lost"],
    )
    _create_enum_if_not_exists("leadscorelabelenum", ["cold", "warm", "hot", "urgent"])
    lead_source_enum = postgresql.ENUM(
        "facebook", "instagram", "google", "portal_zap", "portal_viva", "olx", "site", "manual", "referral",
        name="leadsourceenum", create_type=False
    )
    lead_stage_enum = postgresql.ENUM(
        "new", "contacted", "qualified", "visit_scheduled", "visiting", "proposal", "negotiating", "won", "lost",
        name="leadstageenum", create_type=False
    )
    lead_score_enum = postgresql.ENUM("cold", "warm", "hot", "urgent", name="leadscorelabelenum", create_type=False)
    op.create_table(
        "leads",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("tenant_id", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("email_encrypted", sa.Text(), nullable=True),
        sa.Column("phone_encrypted", sa.Text(), nullable=True),
        sa.Column("cpf_encrypted", sa.Text(), nullable=True),
        sa.Column("source", lead_source_enum, server_default="manual"),
        sa.Column("source_campaign", sa.String(255), nullable=True),
        sa.Column("owner_id", sa.Integer(), nullable=True),
        sa.Column("team_id", sa.Integer(), nullable=True),
        sa.Column("development_interest_id", sa.Integer(), nullable=True),
        sa.Column("stage", lead_stage_enum, server_default="new"),
        sa.Column("score", sa.Integer(), server_default="0"),
        sa.Column("score_label", lead_score_enum, server_default="cold"),
        sa.Column("tags", postgresql.ARRAY(sa.Text()), server_default="{}"),
        sa.Column("fgts", sa.Boolean(), nullable=True),
        sa.Column("investor", sa.Boolean(), nullable=True),
        sa.Column("renting", sa.Boolean(), nullable=True),
        sa.Column("lost_reason", sa.Text(), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("external_id", sa.String(255), nullable=True),
        sa.Column("created_by", sa.Integer(), nullable=True),
        sa.Column("updated_by", sa.Integer(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("NOW()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("NOW()")),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["development_interest_id"], ["developments.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["tenant_id"], ["tenants.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_leads_tenant_id", "leads", ["tenant_id"])
    op.create_index("ix_leads_tenant_id_stage", "leads", ["tenant_id", "stage"])
    op.create_index("ix_leads_tenant_id_owner_id", "leads", ["tenant_id", "owner_id"])
    op.execute("CREATE INDEX ix_leads_tenant_id_score_desc ON leads (tenant_id, score DESC)")
    op.execute("""
        CREATE TRIGGER set_updated_at_leads
        BEFORE UPDATE ON leads FOR EACH ROW
        EXECUTE FUNCTION set_updated_at_column();
    """)

    # ── lead_interactions ─────────────────────────────────────────────────
    _create_enum_if_not_exists(
        "interactionchannelenum",
        ["whatsapp", "call", "email", "visit", "note", "audio_note", "system"],
    )
    _create_enum_if_not_exists("interactiondirectionenum", ["inbound", "outbound", "internal"])
    _create_enum_if_not_exists("transcriptionstatusenum", ["pending", "processing", "done", "failed"])
    _create_enum_if_not_exists("sentimentenum", ["positive", "neutral", "negative", "frustrated"])
    channel_enum = postgresql.ENUM(
        "whatsapp", "call", "email", "visit", "note", "audio_note", "system",
        name="interactionchannelenum", create_type=False
    )
    direction_enum = postgresql.ENUM("inbound", "outbound", "internal", name="interactiondirectionenum", create_type=False)
    transcription_enum = postgresql.ENUM("pending", "processing", "done", "failed", name="transcriptionstatusenum", create_type=False)
    sentiment_enum = postgresql.ENUM("positive", "neutral", "negative", "frustrated", name="sentimentenum", create_type=False)
    op.create_table(
        "lead_interactions",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("lead_id", sa.BigInteger(), nullable=False),
        sa.Column("tenant_id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("channel", channel_enum, nullable=False),
        sa.Column("direction", direction_enum, nullable=True),
        sa.Column("content", sa.Text(), nullable=True),
        sa.Column("audio_url", sa.Text(), nullable=True),
        sa.Column("transcription_status", transcription_enum, nullable=True),
        sa.Column("sentiment", sentiment_enum, nullable=True),
        sa.Column("duration_seconds", sa.Integer(), nullable=True),
        sa.Column("metadata", postgresql.JSONB(), nullable=True),
        sa.Column("created_by", sa.Integer(), nullable=True),
        sa.Column("updated_by", sa.Integer(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("NOW()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("NOW()")),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["lead_id"], ["leads.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["tenant_id"], ["tenants.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_lead_interactions_lead_id", "lead_interactions", ["lead_id"])
    op.create_index("ix_lead_interactions_tenant_id_lead_id", "lead_interactions", ["tenant_id", "lead_id"])
    op.execute("CREATE INDEX ix_lead_interactions_tenant_id_created_at ON lead_interactions (tenant_id, created_at DESC)")
    op.execute("""
        CREATE TRIGGER set_updated_at_lead_interactions
        BEFORE UPDATE ON lead_interactions FOR EACH ROW
        EXECUTE FUNCTION set_updated_at_column();
    """)


def downgrade() -> None:
    op.execute("DROP TRIGGER IF EXISTS set_updated_at_lead_interactions ON lead_interactions")
    op.drop_table("lead_interactions")
    op.execute("DROP TYPE IF EXISTS sentimentenum")
    op.execute("DROP TYPE IF EXISTS transcriptionstatusenum")
    op.execute("DROP TYPE IF EXISTS interactiondirectionenum")
    op.execute("DROP TYPE IF EXISTS interactionchannelenum")

    op.execute("DROP TRIGGER IF EXISTS set_updated_at_leads ON leads")
    op.drop_table("leads")
    op.execute("DROP TYPE IF EXISTS leadscorelabelenum")
    op.execute("DROP TYPE IF EXISTS leadstageenum")
    op.execute("DROP TYPE IF EXISTS leadsourceenum")

    op.drop_constraint("uq_units_development_id_unit_number", "units", type_="unique")
    op.execute("DROP TRIGGER IF EXISTS set_updated_at_units ON units")
    op.drop_table("units")
    op.execute("DROP TYPE IF EXISTS unitstatusenum")
    op.execute("DROP TYPE IF EXISTS unittypeenum")

    op.execute("DROP TRIGGER IF EXISTS set_updated_at_developments ON developments")
    op.drop_table("developments")
    op.execute("DROP TYPE IF EXISTS developmentstatusenum")

    op.drop_table("tenants")
    op.execute("DROP TYPE IF EXISTS planenum")
    op.execute("DROP FUNCTION IF EXISTS set_updated_at_column()")
