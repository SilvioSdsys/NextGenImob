"""Create documents table.

Revision ID: 0010
Revises: 0009
Create Date: 2026-03-20

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import ENUM, JSONB


revision: str = "0010"
down_revision: Union[str, None] = "0009"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute("""
        DO $$ BEGIN
            CREATE TYPE document_type_enum AS ENUM (
                'rg', 'cpf', 'income_proof', 'address_proof',
                'fgts_statement', 'bank_statement', 'marriage_cert', 'other'
            );
        EXCEPTION WHEN duplicate_object THEN NULL; END $$;
    """)
    op.execute("""
        DO $$ BEGIN
            CREATE TYPE document_status_enum AS ENUM (
                'pending', 'uploaded', 'processing', 'validated', 'rejected'
            );
        EXCEPTION WHEN duplicate_object THEN NULL; END $$;
    """)
    op.execute("""
        DO $$ BEGIN
            CREATE TYPE document_ocr_status_enum AS ENUM (
                'pending', 'processing', 'done', 'failed', 'skipped'
            );
        EXCEPTION WHEN duplicate_object THEN NULL; END $$;
    """)

    doc_type_enum = ENUM(
        "rg", "cpf", "income_proof", "address_proof",
        "fgts_statement", "bank_statement", "marriage_cert", "other",
        name="document_type_enum", create_type=False,
    )
    doc_status_enum = ENUM(
        "pending", "uploaded", "processing", "validated", "rejected",
        name="document_status_enum", create_type=False,
    )
    doc_ocr_enum = ENUM(
        "pending", "processing", "done", "failed", "skipped",
        name="document_ocr_status_enum", create_type=False,
    )

    op.create_table(
        "documents",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("tenant_id", sa.Integer(), nullable=False),
        sa.Column("lead_id", sa.Integer(), nullable=False),
        sa.Column("proposal_id", sa.Integer(), sa.ForeignKey("proposals.id", ondelete="SET NULL"), nullable=True),
        sa.Column("type", doc_type_enum, nullable=False),
        sa.Column("file_name", sa.String(500), nullable=True),
        sa.Column("file_url", sa.Text(), nullable=True),
        sa.Column("s3_key", sa.Text(), nullable=True),
        sa.Column("file_size_kb", sa.Integer(), nullable=True),
        sa.Column("file_hash", sa.String(64), nullable=True),
        sa.Column("mime_type", sa.String(100), nullable=True),
        sa.Column("status", doc_status_enum, nullable=False, server_default="pending"),
        sa.Column("ocr_status", doc_ocr_enum, nullable=True),
        sa.Column("ocr_data", JSONB, nullable=True),
        sa.Column("ocr_confidence", sa.Numeric(4, 2), nullable=True),
        sa.Column("rejection_reason", sa.Text(), nullable=True),
        sa.Column("rejected_by", sa.Integer(), nullable=True),
        sa.Column("upload_token", sa.String(255), nullable=True),
        sa.Column("upload_token_expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("uploaded_by_lead", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column("validated_by", sa.Integer(), nullable=True),
        sa.Column("validated_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_by", sa.Integer(), nullable=True),
        sa.Column("updated_by", sa.Integer(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_documents_tenant_id", "documents", ["tenant_id"])
    op.create_index("ix_documents_lead_id", "documents", ["lead_id"])
    op.create_index("ix_documents_proposal_id", "documents", ["proposal_id"])
    op.create_index("ix_documents_upload_token", "documents", ["upload_token"], unique=True)
    op.create_index("ix_documents_status_tenant", "documents", ["status", "tenant_id"])


def downgrade() -> None:
    op.drop_table("documents")
    op.execute("DROP TYPE IF EXISTS document_ocr_status_enum")
    op.execute("DROP TYPE IF EXISTS document_status_enum")
    op.execute("DROP TYPE IF EXISTS document_type_enum")
