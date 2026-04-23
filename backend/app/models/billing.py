"""
Billing (Plano/Assinatura + Carteira de Créditos + Ledger).

Este módulo é a base do Módulo 0 (SaaS monetização):
  - planos e status de assinatura
  - carteiras de créditos por tenant
  - ledger imutável (CreditTransaction) para auditoria/consistência

Observação: billing é "imutável" no sentido de não usar soft-delete.
Ainda assim, adicionamos created_at/updated_at para consultas e manutenção.
"""

from __future__ import annotations

import enum
from datetime import datetime
from typing import Optional

import sqlalchemy as sa
from sqlalchemy import BigInteger, Boolean, DateTime, Enum as SAEnum, ForeignKey, Integer, String, Text
from sqlalchemy.dialects.postgresql import ARRAY, JSONB
from sqlalchemy.orm import Mapped, relationship, mapped_column

from app.models.base import Base


class SubscriptionStatusEnum(str, enum.Enum):
    active = "active"
    past_due = "past_due"
    grace_period = "grace_period"
    suspended = "suspended"
    cancelled = "cancelled"


class CreditTypeEnum(str, enum.Enum):
    whatsapp = "whatsapp"
    serasa = "serasa"
    signature = "signature"
    ocr = "ocr"
    ai = "ai"


class SubscriptionPlan(Base):
    __tablename__ = "subscription_plans"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(100), nullable=False, unique=True, index=True)
    price_monthly_brl: Mapped[sa.Numeric] = mapped_column(sa.Numeric(10, 2), nullable=False)

    max_leads_per_month: Mapped[int] = mapped_column(Integer, nullable=False)  # -1 ilimitado
    max_active_users: Mapped[int] = mapped_column(Integer, nullable=False)  # -1 ilimitado
    max_developments: Mapped[int] = mapped_column(Integer, nullable=False)  # -1 ilimitado

    features_enabled: Mapped[list[str]] = mapped_column(
        ARRAY(String),
        nullable=False,
        default=list,
    )

    included_whatsapp_credits: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    included_serasa_credits: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    included_signature_credits: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    included_ocr_credits: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    included_ai_credits: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    sla_hours: Mapped[int] = mapped_column(Integer, nullable=False, default=72)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)


class TenantSubscription(Base):
    """
    Assinatura do tenant.

    Controla:
      - status atual (active/past_due/grace_period/suspended/cancelled)
      - fim do período e fim de grace (quando aplicável)
      - período atual usado para contadores mensais (ex.: leads)
    """

    __tablename__ = "tenant_subscriptions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    tenant_id: Mapped[int] = mapped_column(Integer, ForeignKey("tenants.id"), nullable=False, unique=True, index=True)
    plan_id: Mapped[int] = mapped_column(Integer, ForeignKey("subscription_plans.id"), nullable=False)

    status: Mapped[SubscriptionStatusEnum] = mapped_column(
        SAEnum(
            SubscriptionStatusEnum,
            name="subscription_status_enum",
            create_type=False,
        ),
        nullable=False,
        default=SubscriptionStatusEnum.active,
        index=True,
    )

    current_period_start: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    current_period_end: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    grace_period_end: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    stripe_subscription_id: Mapped[Optional[str]] = mapped_column(String(255), nullable=True, index=True)
    stripe_customer_id: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)

    cancel_at_period_end: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    cancelled_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    leads_used_current_month: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    # created_at/updated_at (sem deleted_at — billing não soft-delete)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=sa.func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=sa.func.now(), onupdate=sa.func.now(), nullable=False)

    plan: Mapped["SubscriptionPlan"] = relationship("SubscriptionPlan", lazy="joined")
    tenant: Mapped["Tenant"] = relationship("Tenant", back_populates="subscription", uselist=False)


class CreditWallet(Base):
    __tablename__ = "credit_wallets"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    tenant_id: Mapped[int] = mapped_column(Integer, ForeignKey("tenants.id"), nullable=False, unique=True, index=True)

    whatsapp_credits: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    serasa_credits: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    signature_credits: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    ocr_credits: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    ai_credits: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=sa.func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=sa.func.now(), onupdate=sa.func.now(), nullable=False)

    tenant: Mapped["Tenant"] = relationship("Tenant", back_populates="wallet", uselist=False)


class CreditTransaction(Base):
    """
    Ledger imutável append-only.

    Observação:
      - amount negativo => consumo
      - amount positivo => crédito
    """

    __tablename__ = "credit_transactions"

    # SQLite só autoincrementa automaticamente quando o PK é um INTEGER primary key.
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    tenant_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    user_id: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)

    credit_type: Mapped[CreditTypeEnum] = mapped_column(
        SAEnum(
            CreditTypeEnum,
            name="credit_type_enum",
            create_type=False,
        ),
        nullable=False,
        index=True,
    )
    amount: Mapped[int] = mapped_column(Integer, nullable=False)
    balance_after: Mapped[int] = mapped_column(Integer, nullable=False)

    reference_type: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    reference_id: Mapped[Optional[int]] = mapped_column(BigInteger, nullable=True)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=sa.func.now(), nullable=False)

