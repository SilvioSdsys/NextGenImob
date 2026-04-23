"""Índices críticos de produção (Vol. 6, §4.4) — IF NOT EXISTS, sem CONCURRENTLY.

Em produção com tabelas grandes, executar manualmente a variante CONCURRENTLY
fora de transação (ver docstring em upgrade).

Revision ID: 0027
Revises: 0026
"""

from alembic import op

revision = "0027"
down_revision = "0026"
branch_labels = None
depends_on = None


def upgrade() -> None:
    """
    CREATE INDEX IF NOT EXISTS — idempotente dentro da migration.

    **Produção:** para evitar bloqueio prolongado em tabelas grandes, preferir:
    SET SESSION ...; CREATE INDEX CONCURRENTLY IF NOT EXISTS ...;
    (não pode estar dentro de transação BEGIN/COMMIT do Alembic).
    """
    # leads — listagens por tenant/stage/corretor ordenadas por data
    op.execute(
        """
        CREATE INDEX IF NOT EXISTS idx_leads_tenant_stage_owner_created
        ON leads (tenant_id, stage, owner_id, created_at DESC)
        WHERE deleted_at IS NULL
        """
    )
    op.execute(
        """
        CREATE INDEX IF NOT EXISTS idx_leads_tenant_phone_encrypted
        ON leads (tenant_id, phone_encrypted)
        WHERE phone_encrypted IS NOT NULL AND deleted_at IS NULL
        """
    )
    op.execute(
        """
        CREATE INDEX IF NOT EXISTS idx_leads_tenant_email_encrypted
        ON leads (tenant_id, email_encrypted)
        WHERE email_encrypted IS NOT NULL AND deleted_at IS NULL
        """
    )
    op.execute(
        """
        CREATE INDEX IF NOT EXISTS idx_leads_tenant_score_label_created
        ON leads (tenant_id, score_label, created_at DESC)
        WHERE score_label IS NOT NULL AND deleted_at IS NULL
        """
    )

    # units — inventário e reservas expirando
    op.execute(
        """
        CREATE INDEX IF NOT EXISTS idx_units_development_status
        ON units (development_id, status)
        WHERE deleted_at IS NULL
        """
    )
    op.execute(
        """
        CREATE INDEX IF NOT EXISTS idx_units_status_reserved_until
        ON units (status, reserved_until)
        WHERE status = 'reserved' AND reserved_until IS NOT NULL AND deleted_at IS NULL
        """
    )

    # roulette_assignments — coluna temporal real: assigned_at (não há created_at)
    op.execute(
        """
        CREATE INDEX IF NOT EXISTS idx_roulette_assignments_lead_status_created
        ON roulette_assignments (lead_id, status, assigned_at DESC)
        """
    )

    op.execute(
        """
        CREATE INDEX IF NOT EXISTS idx_lead_interactions_lead_created
        ON lead_interactions (lead_id, created_at DESC)
        """
    )

    # gamification_events — tabela ainda não existe no schema NextGen; índice omitido.
    # Quando a tabela for criada, adicionar:
    # CREATE INDEX IF NOT EXISTS idx_gamification_events_tenant_user_created
    #   ON gamification_events (tenant_id, user_id, created_at DESC);

    op.execute(
        """
        CREATE INDEX IF NOT EXISTS idx_audit_logs_tenant_action_created
        ON audit_logs_imob (tenant_id, action, created_at DESC)
        """
    )


def downgrade() -> None:
    op.execute("DROP INDEX IF EXISTS idx_audit_logs_tenant_action_created")
    op.execute("DROP INDEX IF EXISTS idx_lead_interactions_lead_created")
    op.execute("DROP INDEX IF EXISTS idx_roulette_assignments_lead_status_created")
    op.execute("DROP INDEX IF EXISTS idx_units_status_reserved_until")
    op.execute("DROP INDEX IF EXISTS idx_units_development_status")
    op.execute("DROP INDEX IF EXISTS idx_leads_tenant_score_label_created")
    op.execute("DROP INDEX IF EXISTS idx_leads_tenant_email_encrypted")
    op.execute("DROP INDEX IF EXISTS idx_leads_tenant_phone_encrypted")
    op.execute("DROP INDEX IF EXISTS idx_leads_tenant_stage_owner_created")
