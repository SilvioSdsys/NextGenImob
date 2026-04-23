"""Integração ERP (Sienge, Omie, SAP, webhook genérico)."""

from __future__ import annotations

import enum
from datetime import datetime
from typing import Any, Optional

from sqlalchemy import BigInteger, Boolean, DateTime, Enum as SAEnum, Integer, String, Text, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, BaseModel


class ERPTypeEnum(str, enum.Enum):
    sienge = "sienge"
    omie = "omie"
    sap = "sap"
    generic = "generic"


class ERPSyncStatusEnum(str, enum.Enum):
    pending = "pending"
    success = "success"
    failed = "failed"
    retrying = "retrying"


_erp_type_col = SAEnum(
    ERPTypeEnum,
    name="erp_type_enum",
    values_callable=lambda x: [e.value for e in x],
    create_type=False,
)

_sync_status_col = SAEnum(
    ERPSyncStatusEnum,
    name="erp_sync_status_enum",
    values_callable=lambda x: [e.value for e in x],
    create_type=False,
)


class TenantERPConfig(BaseModel):
    """Configuração de integração ERP por tenant."""

    __tablename__ = "tenant_erp_configs"
    __table_args__ = ({"comment": "Config ERP por tenant"},)

    erp_type: Mapped[ERPTypeEnum] = mapped_column(_erp_type_col, nullable=False)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    webhook_url: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    webhook_secret: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    api_key: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    api_base_url: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    sync_on_sale: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    sync_on_cancel: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    inbound_secret: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    erp_config: Mapped[Optional[dict[str, Any]]] = mapped_column(JSONB, nullable=True)


class ERPSyncLog(Base):
    """Log append-only de tentativas de sync com ERP (sem updated_at / deleted_at)."""

    __tablename__ = "erp_sync_logs"
    __table_args__ = ({"comment": "Auditoria de webhooks ERP"},)

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    tenant_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    erp_config_id: Mapped[int] = mapped_column(Integer, nullable=False)
    customer_id: Mapped[Optional[int]] = mapped_column(Integer, nullable=True, index=True)
    contract_id: Mapped[Optional[int]] = mapped_column(Integer, nullable=True, index=True)
    event_type: Mapped[str] = mapped_column(String(50), nullable=False)
    status: Mapped[ERPSyncStatusEnum] = mapped_column(
        _sync_status_col,
        nullable=False,
        default=ERPSyncStatusEnum.pending,
    )
    attempt_number: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    payload_sent: Mapped[Optional[dict[str, Any]]] = mapped_column(JSONB, nullable=True)
    response_status: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    response_body: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    duration_ms: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )
