"""Modelo UnitPriceHistory (histórico de preços — imutável, apenas INSERT)."""
from datetime import datetime
from decimal import Decimal

from sqlalchemy import DateTime, ForeignKey, Integer, Numeric, Text, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base


class UnitPriceHistory(Base):
    """
    Histórico de preços da unidade. Imutável: nunca UPDATE ou DELETE, apenas INSERT.
    """
    __tablename__ = "unit_price_history"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    unit_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("units.id", ondelete="CASCADE"), nullable=False, index=True
    )
    tenant_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    old_price: Mapped[Decimal] = mapped_column(Numeric(15, 2), nullable=False)
    new_price: Mapped[Decimal] = mapped_column(Numeric(15, 2), nullable=False)
    change_reason: Mapped[str] = mapped_column(Text, nullable=False)
    changed_by: Mapped[int] = mapped_column(Integer, nullable=False)
    changed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    unit: Mapped["Unit"] = relationship("Unit", back_populates="price_history")
