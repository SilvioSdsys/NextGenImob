"""Modelo Visit (agenda de visitas de leads)."""
from __future__ import annotations

import enum
from datetime import datetime
from typing import Optional

from sqlalchemy import DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import BaseModel


class VisitLocationTypeEnum(str, enum.Enum):
    stand = "stand"
    apartamento_modelo = "apartamento_modelo"
    terreno = "terreno"
    online = "online"


class VisitStatusEnum(str, enum.Enum):
    agendada = "agendada"
    realizada = "realizada"
    cancelada = "cancelada"
    remarcada = "remarcada"


class Visit(BaseModel):
    __tablename__ = "visits"

    lead_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("leads.id", ondelete="CASCADE"), nullable=False, index=True
    )
    owner_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    development_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("developments.id", ondelete="SET NULL"), nullable=True, index=True
    )
    data_visita: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, index=True)
    local: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    tipo_local: Mapped[Optional[VisitLocationTypeEnum]] = mapped_column(nullable=True)
    observacoes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    status: Mapped[VisitStatusEnum] = mapped_column(default=VisitStatusEnum.agendada, nullable=False, index=True)
