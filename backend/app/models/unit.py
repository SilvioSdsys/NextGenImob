"""Modelo Unit (unidade)."""
from __future__ import annotations

import enum
from datetime import datetime
from decimal import Decimal

from sqlalchemy import DateTime, Enum as SQLEnum, ForeignKey, Integer, Numeric, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import BaseModel


class UnitTypeEnum(str, enum.Enum):
    studio = "studio"
    one_br = "1br"
    two_br = "2br"
    three_br = "3br"
    four_br = "4br"
    penthouse = "penthouse"
    commercial = "commercial"


class UnitStatusEnum(str, enum.Enum):
    available = "available"
    reserved = "reserved"
    sold = "sold"
    blocked = "blocked"


class UnitCategory(str, enum.Enum):
    """Categoria da unidade (complementa type: studio/1br/… ou commercial para lote)."""

    apartment = "apartment"
    house = "house"
    lot = "lot"
    commercial = "commercial"
    penthouse = "penthouse"


# PostgreSQL guarda os *valores* (1br, 2br, 3br). O SQLAlchemy, por padrão, espera os *nomes*
# dos membros (one_br, two_br) → LookupError ao ler linhas do banco.
_unit_type_column = SQLEnum(
    UnitTypeEnum,
    name="unittypeenum",
    values_callable=lambda obj: [e.value for e in obj],
    create_type=False,
)


class Unit(BaseModel):
    __tablename__ = "units"
    __table_args__ = (
        {"comment": "Unidades"},
    )

    development_id: Mapped[int] = mapped_column(ForeignKey("developments.id"), nullable=False, index=True)
    floor: Mapped[int] = mapped_column(Integer, nullable=False)
    unit_number: Mapped[str] = mapped_column(String(20), nullable=False)
    block: Mapped[str | None] = mapped_column(String(50), nullable=True)
    section: Mapped[str | None] = mapped_column(String(50), nullable=True)
    category: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default=UnitCategory.apartment.value,
    )
    type: Mapped[UnitTypeEnum] = mapped_column(_unit_type_column, nullable=False)
    area_m2: Mapped[Decimal] = mapped_column(Numeric(8, 2), nullable=False)
    base_price: Mapped[Decimal] = mapped_column(Numeric(15, 2), nullable=False)
    current_price: Mapped[Decimal] = mapped_column(Numeric(15, 2), nullable=False)
    status: Mapped[UnitStatusEnum] = mapped_column(default=UnitStatusEnum.available, index=True)
    reserved_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    reserved_by: Mapped[int | None] = mapped_column(Integer, nullable=True)
    floor_plan_x: Mapped[int | None] = mapped_column(Integer, nullable=True)
    floor_plan_y: Mapped[int | None] = mapped_column(Integer, nullable=True)
    floor_plan_width: Mapped[int | None] = mapped_column(Integer, nullable=True)
    floor_plan_height: Mapped[int | None] = mapped_column(Integer, nullable=True)

    development: Mapped["Development"] = relationship("Development", back_populates="units")
    price_history: Mapped[list["UnitPriceHistory"]] = relationship(
        "UnitPriceHistory", back_populates="unit", order_by="UnitPriceHistory.changed_at.desc()"
    )
