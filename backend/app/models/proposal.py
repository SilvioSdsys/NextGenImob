"""Modelo Proposal (proposta financeira Lead + Unidade)."""
from __future__ import annotations

import enum
from datetime import datetime
from decimal import Decimal
from typing import Any, Optional

from sqlalchemy import DateTime, Enum as SQLEnum, ForeignKey, Integer, Numeric, String, Text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import BaseModel


class ProposalStatusEnum(str, enum.Enum):
    draft = "draft"
    pending_approval = "pending_approval"
    approved = "approved"
    rejected = "rejected"
    cancelled = "cancelled"
    won = "won"


class Proposal(BaseModel):
    """
    Proposta financeira vinculando Lead + Unidade.
    Estados: draft, pending_approval, approved, rejected, cancelled, won.
    """
    __tablename__ = "proposals"

    lead_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    unit_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("units.id", ondelete="CASCADE"), nullable=False, index=True
    )
    broker_id: Mapped[int] = mapped_column(Integer, nullable=False)

    entry_value: Mapped[Decimal] = mapped_column(Numeric(15, 2), nullable=False)
    entry_percent: Mapped[Decimal] = mapped_column(Numeric(5, 2), nullable=False)
    monthly_installments: Mapped[int] = mapped_column(Integer, nullable=False)
    monthly_value: Mapped[Decimal] = mapped_column(Numeric(15, 2), nullable=False)
    balloon_schedule: Mapped[Optional[list]] = mapped_column(JSONB, nullable=True, default=list)
    keys_value: Mapped[Optional[Decimal]] = mapped_column(Numeric(15, 2), nullable=True)

    total_value: Mapped[Decimal] = mapped_column(Numeric(15, 2), nullable=False)
    discount_value: Mapped[Decimal] = mapped_column(Numeric(15, 2), nullable=False, default=Decimal("0"))
    discount_percent: Mapped[Decimal] = mapped_column(Numeric(5, 2), nullable=False, default=Decimal("0"))

    status: Mapped[ProposalStatusEnum] = mapped_column(
        SQLEnum(ProposalStatusEnum, name="proposal_status_enum", create_type=False),
        default=ProposalStatusEnum.draft,
        nullable=False,
        index=True,
    )
    approved_by: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    approved_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    rejection_reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    numero_proposta: Mapped[Optional[str]] = mapped_column(String(50), nullable=True, index=True)
    observacoes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    validade_proposta: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    forma_pagamento: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    banco_financiamento: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    aprovado_por: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    aprovado_em: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    rejeitado_por: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    rejeitado_em: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    motivo_rejeicao: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    pdf_url: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    pending_approval_celery_task_id: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)

    unit: Mapped["Unit"] = relationship("Unit")
