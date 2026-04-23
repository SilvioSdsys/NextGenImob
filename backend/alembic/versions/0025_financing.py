"""Financiamento bancário — processos, documentos, timeline (Prompt 7-B).

Revision ID: 0025
Revises: 0024
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision = "0025"
down_revision = "0024"
branch_labels = None
depends_on = None


def upgrade() -> None:
    for stmt in (
        """
        DO $$ BEGIN
            CREATE TYPE financing_modality_enum AS ENUM (
                'fgts_poupanca', 'fgts_direto', 'carta_credito', 'direto_caixa', 'outros'
            );
        EXCEPTION WHEN duplicate_object THEN null; END $$;
        """,
        """
        DO $$ BEGIN
            CREATE TYPE financing_status_enum AS ENUM (
                'nao_iniciado', 'documentacao', 'analise_banco', 'complementacao',
                'aprovado', 'aprovado_parcial', 'reprovado', 'contrato_banco',
                'liberado', 'cancelado'
            );
        EXCEPTION WHEN duplicate_object THEN null; END $$;
        """,
        """
        DO $$ BEGIN
            CREATE TYPE financing_doc_type_enum AS ENUM (
                'rg', 'cpf', 'comprovante_renda', 'imposto_renda', 'extrato_fgts',
                'extrato_bancario', 'comprovante_estado_civil', 'certidao_nascimento',
                'contrato_social', 'outros'
            );
        EXCEPTION WHEN duplicate_object THEN null; END $$;
        """,
    ):
        op.execute(stmt)

    _mod = postgresql.ENUM(
        "fgts_poupanca",
        "fgts_direto",
        "carta_credito",
        "direto_caixa",
        "outros",
        name="financing_modality_enum",
        create_type=False,
    )
    _st = postgresql.ENUM(
        "nao_iniciado",
        "documentacao",
        "analise_banco",
        "complementacao",
        "aprovado",
        "aprovado_parcial",
        "reprovado",
        "contrato_banco",
        "liberado",
        "cancelado",
        name="financing_status_enum",
        create_type=False,
    )
    _doc = postgresql.ENUM(
        "rg",
        "cpf",
        "comprovante_renda",
        "imposto_renda",
        "extrato_fgts",
        "extrato_bancario",
        "comprovante_estado_civil",
        "certidao_nascimento",
        "contrato_social",
        "outros",
        name="financing_doc_type_enum",
        create_type=False,
    )

    op.create_table(
        "financing_processes",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("tenant_id", sa.Integer(), nullable=False),
        sa.Column("customer_id", sa.Integer(), nullable=False),
        sa.Column("modality", _mod, server_default="fgts_poupanca", nullable=False),
        sa.Column("status", _st, server_default="nao_iniciado", nullable=False),
        sa.Column("bank_name", sa.String(length=100), nullable=True),
        sa.Column("bank_process_id", sa.String(length=100), nullable=True),
        sa.Column("requested_value", sa.Numeric(12, 2), nullable=True),
        sa.Column("approved_value", sa.Numeric(12, 2), nullable=True),
        sa.Column("interest_rate", sa.Numeric(5, 4), nullable=True),
        sa.Column("term_months", sa.Integer(), nullable=True),
        sa.Column("fgts_balance", sa.Numeric(12, 2), nullable=True),
        sa.Column("fgts_queried_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("bank_notes", sa.Text(), nullable=True),
        sa.Column("responsible_id", sa.Integer(), nullable=True),
        sa.Column("submitted_to_bank_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("bank_approved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("credit_released_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_by", sa.Integer(), nullable=True),
        sa.Column("updated_by", sa.Integer(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["customer_id"], ["customers.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("idx_financing_processes_tenant", "financing_processes", ["tenant_id"], unique=False)
    op.create_index(
        "idx_financing_processes_status",
        "financing_processes",
        ["tenant_id", "status"],
        unique=False,
    )
    op.create_index(
        "uq_financing_process_customer_active",
        "financing_processes",
        ["customer_id"],
        unique=True,
        postgresql_where=sa.text("deleted_at IS NULL"),
    )

    op.create_table(
        "financing_documents",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("tenant_id", sa.Integer(), nullable=False),
        sa.Column("process_id", sa.Integer(), nullable=False),
        sa.Column("doc_type", _doc, nullable=False),
        sa.Column("label", sa.String(length=200), nullable=False),
        sa.Column("is_required", sa.Boolean(), server_default="true", nullable=False),
        sa.Column("status", sa.String(length=20), server_default="pending", nullable=False),
        sa.Column("s3_key", sa.String(length=500), nullable=True),
        sa.Column("upload_token", sa.String(length=100), nullable=True),
        sa.Column("upload_token_expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("rejection_reason", sa.Text(), nullable=True),
        sa.Column("validated_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("validated_by", sa.Integer(), nullable=True),
        sa.Column("created_by", sa.Integer(), nullable=True),
        sa.Column("updated_by", sa.Integer(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["process_id"], ["financing_processes.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("upload_token", name="uq_financing_documents_upload_token"),
    )
    op.create_index("idx_financing_documents_process", "financing_documents", ["process_id"], unique=False)
    op.create_index(
        "idx_financing_documents_token",
        "financing_documents",
        ["upload_token"],
        unique=False,
        postgresql_where=sa.text("upload_token IS NOT NULL"),
    )

    op.create_table(
        "financing_timeline",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("tenant_id", sa.Integer(), nullable=False),
        sa.Column("process_id", sa.Integer(), nullable=False),
        sa.Column("event_type", sa.String(length=50), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("created_by", sa.Integer(), nullable=True),
        sa.Column("event_metadata", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["process_id"], ["financing_processes.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "idx_financing_timeline_process",
        "financing_timeline",
        ["process_id", "created_at"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index("idx_financing_timeline_process", table_name="financing_timeline")
    op.drop_table("financing_timeline")
    op.drop_index("idx_financing_documents_token", table_name="financing_documents")
    op.drop_index("idx_financing_documents_process", table_name="financing_documents")
    op.drop_table("financing_documents")
    op.drop_index("uq_financing_process_customer_active", table_name="financing_processes")
    op.drop_index("idx_financing_processes_status", table_name="financing_processes")
    op.drop_index("idx_financing_processes_tenant", table_name="financing_processes")
    op.drop_table("financing_processes")
    op.execute("DROP TYPE IF EXISTS financing_doc_type_enum")
    op.execute("DROP TYPE IF EXISTS financing_status_enum")
    op.execute("DROP TYPE IF EXISTS financing_modality_enum")
