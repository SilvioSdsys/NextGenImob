"""Modelo CreditCheck (análise de crédito Serasa)."""
from __future__ import annotations

from datetime import datetime
from typing import Optional

from sqlalchemy import DateTime, Enum as SAEnum, ForeignKey, Integer, String, Text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import BaseModel


class CreditCheck(BaseModel):
    """
    Análise de crédito via Serasa.
    risk_label: low | medium | high | very_high
    status: pending | processing | done | failed
    CPF armazenado criptografado (cpf_encrypted).
    """
    __tablename__ = "credit_checks"
    __table_args__ = ({"comment": "Consultas de crédito Serasa"},)

    lead_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    proposal_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("proposals.id", ondelete="CASCADE"),
        nullable=False, index=True,
    )
    cpf_encrypted: Mapped[str] = mapped_column(Text, nullable=False)
    score: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    risk_label: Mapped[Optional[str]] = mapped_column(
        SAEnum(
            "low",
            "medium",
            "high",
            "very_high",
            name="credit_risk_enum",
            create_type=False,
        ),
        nullable=True,
    )
    serasa_response: Mapped[Optional[dict]] = mapped_column(JSONB, nullable=True)
    status: Mapped[str] = mapped_column(
        SAEnum(
            "pending",
            "processing",
            "done",
            "failed",
            name="credit_check_status_enum",
            create_type=False,
        ),
        nullable=False,
        default="pending",
        index=True,
    )
    credits_consumed: Mapped[int] = mapped_column(Integer, nullable=False, default=5)
    consulted_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True,
    )
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
