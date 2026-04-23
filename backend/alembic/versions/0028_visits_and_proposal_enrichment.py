"""Visitas + enriquecimento de propostas.

Revision ID: 0028
Revises: 0027
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "0028"
down_revision: Union[str, None] = "0027"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "visits",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("tenant_id", sa.Integer(), nullable=False),
        sa.Column("created_by", sa.Integer(), nullable=True),
        sa.Column("updated_by", sa.Integer(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("lead_id", sa.Integer(), nullable=False),
        sa.Column("owner_id", sa.Integer(), nullable=False),
        sa.Column("development_id", sa.Integer(), nullable=True),
        sa.Column("data_visita", sa.DateTime(timezone=True), nullable=False),
        sa.Column("local", sa.String(length=500), nullable=True),
        sa.Column(
            "tipo_local",
            sa.Enum("stand", "apartamento_modelo", "terreno", "online", name="visitlocationtypeenum"),
            nullable=True,
        ),
        sa.Column(
            "status",
            sa.Enum("agendada", "realizada", "cancelada", "remarcada", name="visitstatusenum"),
            nullable=False,
        ),
        sa.Column("observacoes", sa.Text(), nullable=True),
        sa.ForeignKeyConstraint(["development_id"], ["developments.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["lead_id"], ["leads.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("idx_visits_tenant_owner_data", "visits", ["tenant_id", "owner_id", "data_visita"], unique=False)
    op.create_index("idx_visits_lead", "visits", ["lead_id"], unique=False)
    op.create_index(op.f("ix_visits_tenant_id"), "visits", ["tenant_id"], unique=False)
    op.create_index(op.f("ix_visits_owner_id"), "visits", ["owner_id"], unique=False)
    op.create_index(op.f("ix_visits_development_id"), "visits", ["development_id"], unique=False)
    op.create_index(op.f("ix_visits_data_visita"), "visits", ["data_visita"], unique=False)
    op.create_index(op.f("ix_visits_status"), "visits", ["status"], unique=False)

    op.add_column("proposals", sa.Column("numero_proposta", sa.String(length=50), nullable=True))
    op.add_column("proposals", sa.Column("observacoes", sa.Text(), nullable=True))
    op.add_column("proposals", sa.Column("validade_proposta", sa.DateTime(timezone=True), nullable=True))
    op.add_column("proposals", sa.Column("forma_pagamento", sa.String(length=50), nullable=True))
    op.add_column("proposals", sa.Column("banco_financiamento", sa.String(length=100), nullable=True))
    op.add_column("proposals", sa.Column("aprovado_por", sa.Integer(), nullable=True))
    op.add_column("proposals", sa.Column("aprovado_em", sa.DateTime(timezone=True), nullable=True))
    op.add_column("proposals", sa.Column("rejeitado_por", sa.Integer(), nullable=True))
    op.add_column("proposals", sa.Column("rejeitado_em", sa.DateTime(timezone=True), nullable=True))
    op.add_column("proposals", sa.Column("motivo_rejeicao", sa.Text(), nullable=True))
    op.create_index(op.f("ix_proposals_numero_proposta"), "proposals", ["numero_proposta"], unique=False)


def downgrade() -> None:
    op.drop_index(op.f("ix_proposals_numero_proposta"), table_name="proposals")
    op.drop_column("proposals", "motivo_rejeicao")
    op.drop_column("proposals", "rejeitado_em")
    op.drop_column("proposals", "rejeitado_por")
    op.drop_column("proposals", "aprovado_em")
    op.drop_column("proposals", "aprovado_por")
    op.drop_column("proposals", "banco_financiamento")
    op.drop_column("proposals", "forma_pagamento")
    op.drop_column("proposals", "validade_proposta")
    op.drop_column("proposals", "observacoes")
    op.drop_column("proposals", "numero_proposta")

    op.drop_index(op.f("ix_visits_status"), table_name="visits")
    op.drop_index(op.f("ix_visits_data_visita"), table_name="visits")
    op.drop_index(op.f("ix_visits_development_id"), table_name="visits")
    op.drop_index(op.f("ix_visits_owner_id"), table_name="visits")
    op.drop_index(op.f("ix_visits_tenant_id"), table_name="visits")
    op.drop_index("idx_visits_lead", table_name="visits")
    op.drop_index("idx_visits_tenant_owner_data", table_name="visits")
    op.drop_table("visits")
    op.execute("DROP TYPE IF EXISTS visitstatusenum")
    op.execute("DROP TYPE IF EXISTS visitlocationtypeenum")
