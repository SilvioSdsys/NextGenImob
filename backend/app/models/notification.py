"""Modelos: Notification, UserPushToken."""
import enum
from datetime import datetime

from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, String, Text, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, BaseModel


class NotificationChannelEnum(str, enum.Enum):
    push = "push"
    email = "email"
    whatsapp = "whatsapp"
    in_app = "in_app"


class NotificationStatusEnum(str, enum.Enum):
    pending = "pending"
    sent = "sent"
    delivered = "delivered"
    read = "read"
    failed = "failed"


class Notification(BaseModel):
    __tablename__ = "notifications"
    __table_args__ = ({"comment": "Notificações"},)

    user_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    channel: Mapped[NotificationChannelEnum] = mapped_column(nullable=False)
    status: Mapped[NotificationStatusEnum] = mapped_column(
        default=NotificationStatusEnum.pending, nullable=False
    )
    title: Mapped[str | None] = mapped_column(String(255), nullable=True)
    body: Mapped[str | None] = mapped_column(Text, nullable=True)
    data: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    read_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class PlatformEnum(str, enum.Enum):
    ios = "ios"
    android = "android"
    web = "web"


class UserPushToken(Base):
    __tablename__ = "user_push_tokens"
    __table_args__ = ({"comment": "Tokens push por usuário"},)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    tenant_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    user_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    platform: Mapped[PlatformEnum] = mapped_column(nullable=False)
    token: Mapped[str] = mapped_column(String(500), nullable=False, unique=True)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
