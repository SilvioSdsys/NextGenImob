"""Modelos Contract e Customer (fechamento digital)."""
from __future__ import annotations

from datetime import datetime
from typing import Any, Optional

from sqlalchemy import Boolean, DateTime, Enum as SAEnum, ForeignKey, Integer, String, Text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import BaseModel


class Contract(BaseModel):
    """
    Contrato gerado a partir de uma proposta aprovada.
    Estados: draft, sent_for_signature, partially_signed, fully_signed, cancelled.
    """
    __tablename__ = "contracts"
    __table_args__ = ({"comment": "Contratos de compra e venda"},)

    proposal_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("proposals.id", ondelete="CASCADE"),
        nullable=False, index=True,
    )
    lead_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    unit_id: Mapped[int] = mapped_column(Integer, nullable=False)

    status: Mapped[str] = mapped_column(
        SAEnum(
            "draft",
            "sent_for_signature",
            "partially_signed",
            "fully_signed",
            "cancelled",
            name="contract_status_enum",
            create_type=False,
        ),
        nullable=False,
        default="draft",
        index=True,
    )
    s3_key: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    pdf_hash: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    template_id: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)

    signatories: Mapped[list] = mapped_column(JSONB, nullable=False, default=list)

    clicksign_envelope_id: Mapped[Optional[str]] = mapped_column(
        String(255), nullable=True, index=True,
    )
    sent_for_signature_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True,
    )
    fully_signed_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True,
    )
    cancelled_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True,
    )
    cancellation_reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    credit_risk_override: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    credit_risk_override_by: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    credit_risk_override_reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)


class Customer(BaseModel):
    """
    Comprador confirmado após assinatura do contrato (finalize_sale).
    """
    __tablename__ = "customers"
    __table_args__ = ({"comment": "Clientes (pós-venda)"},)

    lead_id: Mapped[int] = mapped_column(Integer, nullable=False, unique=True, index=True)
    contract_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("contracts.id", ondelete="CASCADE"),
        nullable=False, unique=True,
    )
    portal_access_token: Mapped[Optional[str]] = mapped_column(
        String(255), nullable=True, unique=True,
    )
    welcome_email_sent_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True,
    )
    erp_webhook_sent_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True,
    )
    erp_webhook_response: Mapped[Optional[dict]] = mapped_column(JSONB, nullable=True)
