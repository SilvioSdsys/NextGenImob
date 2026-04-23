"""Billing SaaS core: planos, assinaturas, carteiras e ledger.

Revision ID: 0021
Revises: 0016
Create Date: 2026-03-20
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import ARRAY, ENUM, JSONB


# revision identifiers, used by Alembic.
revision = "0021"
down_revision = "0016"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # ── ENUMs ────────────────────────────────────────────────────────────────
    op.execute(
        """
        DO $$
        BEGIN
            CREATE TYPE subscription_status_enum AS ENUM (
                'active', 'past_due', 'grace_period', 'suspended', 'cancelled'
            );
        EXCEPTION WHEN duplicate_object THEN NULL;
        END $$;
        """
    )
    op.execute(
        """
        DO $$
        BEGIN
            CREATE TYPE credit_type_enum AS ENUM (
                'whatsapp', 'serasa', 'signature', 'ocr', 'ai'
            );
        EXCEPTION WHEN duplicate_object THEN NULL;
        END $$;
        """
    )

    subscription_status = ENUM(
        "active",
        "past_due",
        "grace_period",
        "suspended",
        "cancelled",
        name="subscription_status_enum",
        create_type=False,
    )
    credit_type = ENUM(
        "whatsapp",
        "serasa",
        "signature",
        "ocr",
        "ai",
        name="credit_type_enum",
        create_type=False,
    )

    # ── subscription_plans ──────────────────────────────────────────────────
    op.create_table(
        "subscription_plans",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("name", sa.String(length=100), nullable=False, unique=True, index=True),
        sa.Column("price_monthly_brl", sa.Numeric(10, 2), nullable=False),
        sa.Column("max_leads_per_month", sa.Integer(), nullable=False),
        sa.Column("max_active_users", sa.Integer(), nullable=False),
        sa.Column("max_developments", sa.Integer(), nullable=False),
        sa.Column("features_enabled", ARRAY(sa.String()), nullable=False, server_default="{}"),
        sa.Column("included_whatsapp_credits", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("included_serasa_credits", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("included_signature_credits", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("included_ocr_credits", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("included_ai_credits", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("sla_hours", sa.Integer(), nullable=False, server_default="72"),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("true")),
    )

    # ── tenant_subscriptions ─────────────────────────────────────────────────
    op.create_table(
        "tenant_subscriptions",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("tenant_id", sa.Integer(), sa.ForeignKey("tenants.id"), nullable=False),
        sa.Column("plan_id", sa.Integer(), sa.ForeignKey("subscription_plans.id"), nullable=False),
        sa.Column("status", subscription_status, nullable=False, server_default="active"),
        sa.Column("current_period_start", sa.DateTime(timezone=True), nullable=False),
        sa.Column("current_period_end", sa.DateTime(timezone=True), nullable=False),
        sa.Column("grace_period_end", sa.DateTime(timezone=True), nullable=True),
        sa.Column("stripe_subscription_id", sa.String(length=255), nullable=True, index=True),
        sa.Column("stripe_customer_id", sa.String(length=255), nullable=True),
        sa.Column("cancel_at_period_end", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("cancelled_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("leads_used_current_month", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )

    # ── credit_wallets ─────────────────────────────────────────────────────
    op.create_table(
        "credit_wallets",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("tenant_id", sa.Integer(), sa.ForeignKey("tenants.id"), nullable=False),
        sa.Column("whatsapp_credits", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("serasa_credits", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("signature_credits", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("ocr_credits", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("ai_credits", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )

    # ── credit_transactions (ledger) ───────────────────────────────────────
    op.create_table(
        "credit_transactions",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("tenant_id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=True),
        sa.Column("credit_type", credit_type, nullable=False),
        sa.Column("amount", sa.Integer(), nullable=False),
        sa.Column("balance_after", sa.Integer(), nullable=False),
        sa.Column("reference_type", sa.String(length=50), nullable=True),
        sa.Column("reference_id", sa.BigInteger(), nullable=True),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )

    # ── Índices ─────────────────────────────────────────────────────────────
    op.create_index(
        "idx_credit_transactions_tenant_type",
        "credit_transactions",
        ["tenant_id", "credit_type", sa.text("created_at DESC")],
    )
    op.create_index(
        "idx_tenant_subscriptions_status_non_active",
        "tenant_subscriptions",
        ["status"],
        postgresql_where=sa.text("status != 'active'"),
    )

    # Unique explicit (segurança adicional)
    op.create_unique_constraint("uq_tenant_subscriptions_tenant", "tenant_subscriptions", ["tenant_id"])
    op.create_unique_constraint("uq_credit_wallets_tenant", "credit_wallets", ["tenant_id"])

    # ── Seeds (idempotentes) ───────────────────────────────────────────────
    op.execute(
        """
        INSERT INTO subscription_plans (
            name, price_monthly_brl, max_leads_per_month, max_active_users, max_developments,
            features_enabled,
            included_whatsapp_credits, included_serasa_credits,
            included_signature_credits, included_ocr_credits, included_ai_credits,
            sla_hours, is_active
        ) VALUES
            (
              'Starter', 297.00, 500, 3, 1,
              ARRAY['lead_engine','inventory_basic','analytics_basic']::varchar[],
              0, 0, 0, 0, 0,
              72, true
            ),
            (
              'Professional', 897.00, -1, 15, 5,
              ARRAY['lead_engine','inventory','digital_closing','analytics','whatsapp']::varchar[],
              200, 10, 5, 20, 0,
              24, true
            ),
            (
              'Enterprise', 2497.00, -1, -1, -1,
              ARRAY['lead_engine','inventory','digital_closing','pos_venda','analytics','analytics_ai','whatsapp','white_label']::varchar[],
              1000, 50, 30, 100, 1000,
              4, true
            )
        ON CONFLICT (name) DO NOTHING;
        """
    )

    # Criar assinatura Starter e wallet para tenants existentes
    op.execute(
        """
        INSERT INTO tenant_subscriptions (
            tenant_id, plan_id, status,
            current_period_start, current_period_end,
            grace_period_end, stripe_subscription_id, stripe_customer_id,
            cancel_at_period_end, cancelled_at,
            leads_used_current_month,
            created_at, updated_at
        )
        SELECT
            t.id,
            (SELECT id FROM subscription_plans WHERE name='Starter' LIMIT 1),
            'active',
            NOW(),
            NOW() + INTERVAL '30 days',
            NULL, NULL, NULL,
            false, NULL,
            0,
            NOW(), NOW()
        FROM tenants t
        WHERE NOT EXISTS (
            SELECT 1 FROM tenant_subscriptions ts WHERE ts.tenant_id = t.id
        );
        """
    )

    op.execute(
        """
        INSERT INTO credit_wallets (
            tenant_id,
            whatsapp_credits, serasa_credits, signature_credits, ocr_credits, ai_credits,
            created_at, updated_at
        )
        SELECT
            t.id,
            0, 0, 0, 0, 0,
            NOW(), NOW()
        FROM tenants t
        WHERE NOT EXISTS (
            SELECT 1 FROM credit_wallets cw WHERE cw.tenant_id = t.id
        );
        """
    )


def downgrade() -> None:
    op.drop_table("credit_transactions")
    op.drop_table("credit_wallets")
    op.drop_table("tenant_subscriptions")
    op.drop_table("subscription_plans")
    op.execute("DROP TYPE IF EXISTS credit_type_enum")
    op.execute("DROP TYPE IF EXISTS subscription_status_enum")

