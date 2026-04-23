"""
Service Billing:
  - cache de Subscription/TenantSubscription (Redis opcional)
  - debit/add de créditos com ledger append-only
"""

from __future__ import annotations

import json
import logging
from typing import Any, Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.redis_client import get_redis
from app.models.billing import (
    CreditTransaction,
    CreditTypeEnum,
    CreditWallet,
    TenantSubscription,
    SubscriptionStatusEnum,
)

logger = logging.getLogger(__name__)

PLAN_CACHE_TTL_SECONDS = 300


async def get_tenant_subscription_cached(
    tenant_id: int,
    redis_client: Any,
    db: AsyncSession,
) -> dict[str, Any]:
    """
    Retorna dados do plano do tenant com cache Redis (quando disponível).
    Se Redis falhar, faz fallback para consulta DB sem quebrar o request.
    """
    cache_key = f"tenant:{tenant_id}:subscription"
    try:
        cached = await redis_client.get(cache_key)
        if cached:
            return json.loads(cached)
    except Exception:
        # Não negar acesso por falha de infra de cache.
        logger.debug("Redis cache unavailable for billing", exc_info=True)

    result = await db.execute(
        select(TenantSubscription).where(TenantSubscription.tenant_id == tenant_id)
    )
    sub = result.scalar_one_or_none()
    if not sub:
        raise ValueError(f"Tenant {tenant_id} sem assinatura")

    data = {
        "status": sub.status.value if isinstance(sub.status, SubscriptionStatusEnum) else str(sub.status),
        "plan_name": sub.plan.name if sub.plan else None,
        "price_monthly_brl": float(sub.plan.price_monthly_brl) if sub.plan else None,
        "features_enabled": list(sub.plan.features_enabled) if sub.plan else [],
        "max_leads_per_month": sub.plan.max_leads_per_month if sub.plan else None,
        "max_active_users": sub.plan.max_active_users if sub.plan else None,
        "max_developments": sub.plan.max_developments if sub.plan else None,
        "leads_used_current_month": sub.leads_used_current_month,
        "grace_period_end": sub.grace_period_end.isoformat() if sub.grace_period_end else None,
    }

    try:
        await redis_client.setex(cache_key, PLAN_CACHE_TTL_SECONDS, json.dumps(data))
    except Exception:
        logger.debug("Redis setex failed for billing", exc_info=True)

    return data


async def invalidate_subscription_cache(tenant_id: int, redis_client: Any) -> None:
    try:
        await redis_client.delete(f"tenant:{tenant_id}:subscription")
    except Exception:
        # Sem efeito em caso de indisponibilidade
        logger.debug("Redis invalidate failed", exc_info=True)


async def debit_credits(
    *,
    tenant_id: int,
    credit_type: CreditTypeEnum,
    amount: int,
    reference_type: str,
    reference_id: int,
    description: str,
    user_id: Optional[int],
    db: AsyncSession,
) -> bool:
    """
    Debita créditos e grava CreditTransaction no ledger.
    Retorna False se saldo insuficiente.
    """
    column_map = {
        CreditTypeEnum.whatsapp: CreditWallet.whatsapp_credits,
        CreditTypeEnum.serasa: CreditWallet.serasa_credits,
        CreditTypeEnum.signature: CreditWallet.signature_credits,
        CreditTypeEnum.ocr: CreditWallet.ocr_credits,
        CreditTypeEnum.ai: CreditWallet.ai_credits,
    }
    if credit_type not in column_map:
        raise ValueError(f"Tipo de crédito inválido: {credit_type}")

    col = column_map[credit_type]
    res = await db.execute(
        select(CreditWallet).where(CreditWallet.tenant_id == tenant_id).with_for_update()
    )
    wallet = res.scalar_one_or_none()
    if not wallet:
        raise ValueError(f"Tenant {tenant_id} sem CreditWallet")

    current_balance = getattr(wallet, col.key)
    if current_balance < amount:
        return False

    new_balance = current_balance - amount
    setattr(wallet, col.key, new_balance)

    tx = CreditTransaction(
        tenant_id=tenant_id,
        user_id=user_id,
        credit_type=credit_type,
        amount=-abs(amount),
        balance_after=new_balance,
        reference_type=reference_type,
        reference_id=reference_id,
        description=description,
    )
    db.add(tx)
    return True


async def add_credits(
    *,
    tenant_id: int,
    credit_type: CreditTypeEnum,
    amount: int,
    description: str,
    db: AsyncSession,
) -> int:
    """Adiciona créditos e grava ledger (CreditTransaction). Retorna novo saldo."""
    res = await db.execute(
        select(CreditWallet).where(CreditWallet.tenant_id == tenant_id).with_for_update()
    )
    wallet = res.scalar_one_or_none()
    if not wallet:
        raise ValueError(f"Tenant {tenant_id} sem CreditWallet")

    current = getattr(wallet, f"{credit_type.value}_credits")
    new_balance = current + amount
    setattr(wallet, f"{credit_type.value}_credits", new_balance)

    tx = CreditTransaction(
        tenant_id=tenant_id,
        user_id=None,
        credit_type=credit_type,
        amount=abs(amount),
        balance_after=new_balance,
        reference_type=None,
        reference_id=None,
        description=description,
    )
    db.add(tx)
    return new_balance

