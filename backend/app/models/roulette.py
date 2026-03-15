"""Modelos: RouletteConfig, RouletteAssignment."""
import enum
from datetime import datetime, time

from sqlalchemy import BigInteger, Boolean, DateTime, ForeignKey, Integer, String, Time, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, BaseModel


class DistributionModeEnum(str, enum.Enum):
    round_robin = "round_robin"
    performance = "performance"
    availability = "availability"
    specialty = "specialty"


class RouletteConfig(BaseModel):
    __tablename__ = "roulette_configs"
    __table_args__ = ({"comment": "Configuração da roleta por empreendimento"},)

    development_id: Mapped[int] = mapped_column(ForeignKey("developments.id"), nullable=False)
    brokers: Mapped[list] = mapped_column(JSONB, nullable=False, default=list)
    timeout_seconds: Mapped[int] = mapped_column(Integer, nullable=False, default=120)
    distribution_mode: Mapped[DistributionModeEnum] = mapped_column(
        default=DistributionModeEnum.round_robin
    )
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    working_hours_start: Mapped[time | None] = mapped_column(Time, nullable=True)
    working_hours_end: Mapped[time | None] = mapped_column(Time, nullable=True)
    weekend_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)


class AssignmentStatusEnum(str, enum.Enum):
    pending = "pending"
    accepted = "accepted"
    rejected = "rejected"
    expired = "expired"


class RouletteAssignment(Base):
    __tablename__ = "roulette_assignments"
    __table_args__ = ({"comment": "Atribuições da roleta"},)

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    tenant_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    lead_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("leads.id"), nullable=False)
    user_id: Mapped[int] = mapped_column(Integer, nullable=False)
    assigned_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    responded_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    status: Mapped[AssignmentStatusEnum] = mapped_column(
        default=AssignmentStatusEnum.pending, nullable=False
    )
    rejection_reason: Mapped[str | None] = mapped_column(String(255), nullable=True)
    attempt_number: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    celery_task_id: Mapped[str | None] = mapped_column(String(255), nullable=True)
