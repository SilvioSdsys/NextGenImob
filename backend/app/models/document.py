"""Modelo Document (checklist de documentos da proposta)."""
from __future__ import annotations

import enum
from datetime import datetime
from decimal import Decimal
from typing import Any, Optional

from sqlalchemy import Boolean, DateTime, Enum as SQLEnum, ForeignKey, Integer, Numeric, String, Text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import BaseModel


class DocumentTypeEnum(str, enum.Enum):
    rg = "rg"
    cpf = "cpf"
    income_proof = "income_proof"
    address_proof = "address_proof"
    fgts_statement = "fgts_statement"
    bank_statement = "bank_statement"
    marriage_cert = "marriage_cert"
    other = "other"


class DocumentStatusEnum(str, enum.Enum):
    pending = "pending"
    uploaded = "uploaded"
    processing = "processing"
    validated = "validated"
    rejected = "rejected"


class DocumentOcrStatusEnum(str, enum.Enum):
    pending = "pending"
    processing = "processing"
    done = "done"
    failed = "failed"
    skipped = "skipped"


class Document(BaseModel):
    """
    Documento enviado pelo lead para compor o checklist da proposta.
    Status: pending → uploaded → processing → validated | rejected.
    """
    __tablename__ = "documents"
    __table_args__ = (
        {"comment": "Documentos do checklist da proposta"},
    )

    lead_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    proposal_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("proposals.id", ondelete="SET NULL"), nullable=True, index=True
    )

    type: Mapped[str] = mapped_column(
        String(50),  # store enum value as string for compatibility
        nullable=False,
    )

    file_name: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    file_url: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    s3_key: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    file_size_kb: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    file_hash: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    mime_type: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)

    status: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
        default=DocumentStatusEnum.pending.value,
        index=True,
    )

    ocr_status: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    ocr_data: Mapped[Optional[dict]] = mapped_column(JSONB, nullable=True)
    ocr_confidence: Mapped[Optional[Decimal]] = mapped_column(Numeric(4, 2), nullable=True)

    rejection_reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    rejected_by: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)

    upload_token: Mapped[Optional[str]] = mapped_column(
        String(255), nullable=True, unique=True, index=True
    )
    upload_token_expires_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    uploaded_by_lead: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)

    validated_by: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    validated_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    proposal: Mapped[Optional["Proposal"]] = relationship("Proposal")
