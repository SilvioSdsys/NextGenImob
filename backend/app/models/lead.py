"""Modelo Lead (Intelligence Lead Engine)."""
from __future__ import annotations

import enum
from datetime import datetime
from sqlalchemy import ARRAY, BigInteger, Boolean, DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import BaseModel


class LeadSourceEnum(str, enum.Enum):
    facebook = "facebook"
    instagram = "instagram"
    google = "google"
    vivareal = "vivareal"
    zapimoveis = "zapimoveis"
    portal_zap = "portal_zap"
    portal_viva = "portal_viva"
    olx = "olx"
    site = "site"
    whatsapp = "whatsapp"
    manual = "manual"
    indicacao = "indicacao"
    referral = "referral"
    outro = "outro"


class LeadStageEnum(str, enum.Enum):
    new = "new"
    contacted = "contacted"
    qualified = "qualified"
    visit_scheduled = "visit_scheduled"
    visiting = "visiting"
    proposal = "proposal"
    negotiating = "negotiating"
    won = "won"
    lost = "lost"


class LeadScoreLabelEnum(str, enum.Enum):
    cold = "cold"
    warm = "warm"
    hot = "hot"
    urgent = "urgent"


class EnrichmentStatusEnum(str, enum.Enum):
    pending = "pending"
    processing = "processing"
    completed = "completed"
    failed = "failed"


class Lead(BaseModel):
    __tablename__ = "leads"
    __table_args__ = ({"comment": "Leads"},)

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    email_encrypted: Mapped[str | None] = mapped_column(Text, nullable=True)
    phone_encrypted: Mapped[str | None] = mapped_column(Text, nullable=True)
    cpf_encrypted: Mapped[str | None] = mapped_column(Text, nullable=True)
    source: Mapped[LeadSourceEnum] = mapped_column(default=LeadSourceEnum.manual)
    development_interest_id: Mapped[int | None] = mapped_column(
        ForeignKey("developments.id"), nullable=True
    )
    stage: Mapped[LeadStageEnum] = mapped_column(default=LeadStageEnum.new)
    owner_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    score: Mapped[int | None] = mapped_column(Integer, nullable=True)
    score_label: Mapped[LeadScoreLabelEnum | None] = mapped_column(nullable=True)
    tags: Mapped[list] = mapped_column(ARRAY(Text), default=list)
    fgts: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    investor: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    utm_source: Mapped[str | None] = mapped_column(String(255), nullable=True)
    utm_medium: Mapped[str | None] = mapped_column(String(255), nullable=True)
    utm_campaign: Mapped[str | None] = mapped_column(String(255), nullable=True)
    last_contact_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    enrichment_status: Mapped[EnrichmentStatusEnum] = mapped_column(
        default=EnrichmentStatusEnum.pending
    )
    external_id: Mapped[str | None] = mapped_column(String(255), nullable=True)

    ai_score: Mapped["AILeadScore | None"] = relationship(
        "AILeadScore",
        back_populates="lead",
        uselist=False,
    )
