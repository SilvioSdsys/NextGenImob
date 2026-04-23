"""Schemas Pydantic v2 para Billing (Módulo 0)."""

from __future__ import annotations

from datetime import datetime
from typing import Any, List, Literal, Optional

from pydantic import BaseModel, Field

from app.models.billing import CreditTypeEnum, SubscriptionStatusEnum


class BillingSubscriptionResponse(BaseModel):
    status: str
    plan_name: str
    price_monthly_brl: float
    current_period_start: datetime
    current_period_end: datetime
    grace_period_end: Optional[datetime]
    cancel_at_period_end: bool
    leads_used_current_month: int
    leads_limit: int
    features_enabled: List[str]

    show_payment_banner: bool = False

    model_config = {"from_attributes": True}


class CreditBalanceResponse(BaseModel):
    whatsapp_credits: int
    serasa_credits: int
    signature_credits: int
    ocr_credits: int
    ai_credits: int

    model_config = {"from_attributes": True}


class CreditTransactionResponse(BaseModel):
    id: int
    credit_type: CreditTypeEnum
    amount: int
    balance_after: int
    description: Optional[str]
    created_at: datetime

    model_config = {"from_attributes": True}


class UpgradeRequest(BaseModel):
    plan_name: str


class TenantBillingStatusResponse(BaseModel):
    """Estado mínimo de billing para qualquer usuário autenticado do tenant (banner global)."""

    status: str
    grace_period_end: Optional[datetime] = None
    show_payment_banner: bool = False

    model_config = {"from_attributes": True}


class CreditPurchaseRequest(BaseModel):
    credit_type: str
    amount: int


class TenantOverrideRequest(BaseModel):
    action: Literal["extend_grace_period", "add_credits", "change_plan", "reactivate"]
    params: dict[str, Any] = Field(default_factory=dict)
    reason: str = Field(..., min_length=1)


class SuperAdminTenantResponse(BaseModel):
    id: int
    name: str
    status: SubscriptionStatusEnum
    plan_name: str
    price_monthly_brl: float
    leads_used_current_month: int
    max_leads_per_month: int
    current_period_end: datetime
    grace_period_end: Optional[datetime]
    created_at: datetime

    model_config = {"from_attributes": True}


class BillingInvoiceItem(BaseModel):
    id: str
    amount_brl: float
    status: Literal["paid", "open", "void"]
    due_date: datetime
    paid_at: Optional[datetime] = None
    invoice_url: Optional[str] = None
    mock: bool = False

