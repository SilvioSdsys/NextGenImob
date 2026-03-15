"""BaseModel e AuditMixin: tenant_id, created_by, updated_by, created_at, updated_at, deleted_at."""
from datetime import datetime
from typing import Optional

from sqlalchemy import DateTime, Integer, func
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    """Base declarativa para todos os modelos."""
    type_annotation_map = {
        datetime: DateTime(timezone=True),
    }


class AuditMixin:
    """Mixin de auditoria: tenant_id, created_by, updated_by, created_at, updated_at, deleted_at."""
    __abstract__ = True
    tenant_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    created_by: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    updated_by: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )
    deleted_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)


class BaseModel(Base, AuditMixin):
    """
    Modelo base com id + AuditMixin (soft delete via deleted_at).
    """
    __abstract__ = True
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
