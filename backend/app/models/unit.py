"""Modelo Unit (unidade)."""
import enum
from datetime import datetime
from decimal import Decimal

from sqlalchemy import DateTime, ForeignKey, Integer, Numeric, String
from sqlalchemy.orm import Mapped, mapped_column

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


class Unit(BaseModel):
    __tablename__ = "units"
    __table_args__ = (
        {"comment": "Unidades"},
    )

    development_id: Mapped[int] = mapped_column(ForeignKey("developments.id"), nullable=False)
    floor: Mapped[int] = mapped_column(Integer, nullable=False)
    unit_number: Mapped[str] = mapped_column(String(20), nullable=False)
    type: Mapped[UnitTypeEnum] = mapped_column(nullable=False)
    area_m2: Mapped[Decimal] = mapped_column(Numeric(8, 2), nullable=False)
    base_price: Mapped[Decimal] = mapped_column(Numeric(15, 2), nullable=False)
    current_price: Mapped[Decimal] = mapped_column(Numeric(15, 2), nullable=False)
    status: Mapped[UnitStatusEnum] = mapped_column(default=UnitStatusEnum.available)
    reserved_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    reserved_by: Mapped[int | None] = mapped_column(Integer, nullable=True)
    floor_plan_x: Mapped[int | None] = mapped_column(Integer, nullable=True)
    floor_plan_y: Mapped[int | None] = mapped_column(Integer, nullable=True)
    floor_plan_width: Mapped[int | None] = mapped_column(Integer, nullable=True)
    floor_plan_height: Mapped[int | None] = mapped_column(Integer, nullable=True)
