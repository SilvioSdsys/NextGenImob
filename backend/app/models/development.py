"""Modelo Development (empreendimento)."""
from __future__ import annotations

import enum
from datetime import date
from decimal import Decimal

from sqlalchemy import Date, Integer, Numeric, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import BaseModel


class DevelopmentStatusEnum(str, enum.Enum):
    planning = "planning"
    pre_launch = "pre_launch"
    launched = "launched"
    construction = "construction"
    delivered = "delivered"


class DevelopmentLayoutType(str, enum.Enum):
    """Organização do espelho de vendas."""

    vertical = "vertical"  # edifício — andar → unidade
    horizontal = "horizontal"  # loteamento/casas — quadra → lote/casa
    mixed = "mixed"  # comercial — grade simples / plantas livres


class Development(BaseModel):
    __tablename__ = "developments"
    __table_args__ = (
        {"comment": "Empreendimentos"},
    )

    name: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    address: Mapped[str] = mapped_column(String(500), nullable=False)
    city: Mapped[str] = mapped_column(String(100), nullable=False)
    state: Mapped[str] = mapped_column(String(2), nullable=False)
    status: Mapped[DevelopmentStatusEnum] = mapped_column(
        default=DevelopmentStatusEnum.planning
    )
    launch_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    delivery_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    total_units: Mapped[int] = mapped_column(Integer, default=0)
    floor_plan_image_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    cover_image_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    min_entry_percent: Mapped[Decimal] = mapped_column(Numeric(5, 2), default=20.00)
    max_discount_percent: Mapped[Decimal] = mapped_column(Numeric(5, 2), default=5.00)
    layout_type: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default=DevelopmentLayoutType.vertical.value,
        comment="vertical | horizontal | mixed",
    )

    units: Mapped[list["Unit"]] = relationship(
        "Unit", back_populates="development", lazy="selectin"
    )
