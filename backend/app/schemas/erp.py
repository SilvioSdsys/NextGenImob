"""Schemas API — configuração ERP."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Optional

from pydantic import BaseModel, ConfigDict, Field

from app.models.erp import ERPTypeEnum


class ERPConfigCreate(BaseModel):
    erp_type: ERPTypeEnum
    name: str = Field(..., max_length=100)
    webhook_url: Optional[str] = None
    webhook_secret: Optional[str] = None
    api_key: Optional[str] = None
    api_base_url: Optional[str] = None
    sync_on_sale: bool = True
    sync_on_cancel: bool = False
    inbound_secret: Optional[str] = None
    erp_config: Optional[dict[str, Any]] = None


class ERPConfigUpdate(BaseModel):
    name: Optional[str] = None
    webhook_url: Optional[str] = None
    webhook_secret: Optional[str] = None
    api_key: Optional[str] = None
    api_base_url: Optional[str] = None
    is_active: Optional[bool] = None
    sync_on_sale: Optional[bool] = None
    sync_on_cancel: Optional[bool] = None
    inbound_secret: Optional[str] = None
    erp_config: Optional[dict[str, Any]] = None


class ERPConfigMaskedResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    tenant_id: int
    erp_type: str
    name: str
    webhook_url: Optional[str] = None
    api_base_url: Optional[str] = None
    is_active: bool
    sync_on_sale: bool
    sync_on_cancel: bool
    erp_config: Optional[dict[str, Any]] = None
    api_key: Optional[str] = None
    webhook_secret: Optional[str] = None
    inbound_secret: Optional[str] = None
    created_at: datetime
    updated_at: datetime


class ERPTestWebhookResponse(BaseModel):
    success: bool
    status_code: Optional[int] = None
    error: Optional[str] = None


class ERPSyncLogResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    tenant_id: int
    erp_config_id: int
    customer_id: Optional[int] = None
    contract_id: Optional[int] = None
    event_type: str
    status: str
    attempt_number: int
    payload_sent: Optional[dict[str, Any]] = None
    response_status: Optional[int] = None
    response_body: Optional[str] = None
    error_message: Optional[str] = None
    duration_ms: Optional[int] = None
    created_at: datetime
