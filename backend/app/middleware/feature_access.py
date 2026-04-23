"""
Middlewares (via Depends) para:
  - Feature Flipping por plano (feature_not_in_plan)
  - Grace/suspended: bloquear escrita (account_read_only/account_suspended)
  - Quotas: bloquear criação quando limite do plano estourar (quota_exceeded)

Observação: aqui implementamos como dependências FastAPI para integrar
sem reestruturar os routers existentes.
"""

from __future__ import annotations

import logging
from typing import Any, Optional

from fastapi import Depends, HTTPException
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.redis_client import get_redis
from app.core.rbac import get_db  # wrapper que garante tenant_id via JWT
from app.models.billing import SubscriptionStatusEnum
from app.models.development import Development
from app.models.notification import UserPushToken
from app.services.billing_service import get_tenant_subscription_cached

logger = logging.getLogger(__name__)


async def _get_redis_optional() -> Optional[Any]:
    try:
        return await get_redis()
    except Exception:
        return None


def require_feature(feature_name: str):
    """
    Retorna 402 se:
      - feature não está habilitada no plano
      - conta está suspended/cancelled
    """

    async def _check(
        db: AsyncSession = Depends(get_db),
        redis_client: Optional[Any] = Depends(_get_redis_optional),
    ) -> None:
        tenant_id = db.info.get("tenant_id")
        if tenant_id is None:
            raise HTTPException(status_code=500, detail={"error": "tenant_missing"})

        # Redis opcional; quando ausente, billing_service cai no DB.
        sub = await get_tenant_subscription_cached(
            tenant_id=tenant_id,
            redis_client=redis_client,
            db=db,
        )

        status_value = sub.get("status")
        if feature_name not in (sub.get("features_enabled") or []):
            raise HTTPException(
                status_code=402,
                detail={
                    "error": "feature_not_in_plan",
                    "feature": feature_name,
                    "current_plan": sub.get("plan_name"),
                    "upgrade_url": "https://app.nextgenimob.com.br/billing/upgrade",
                },
            )

        if status_value in (SubscriptionStatusEnum.suspended.value, SubscriptionStatusEnum.cancelled.value):
            raise HTTPException(
                status_code=402,
                detail={
                    "error": "account_suspended",
                    "status": status_value,
                    "message": "Conta suspensa. Regularize o pagamento.",
                },
            )

    return _check


def require_write_access():
    """
    Bloqueia escrita em grace_period/suspended/cancelled.
    GET permitido.
    """

    async def _check(
        db: AsyncSession = Depends(get_db),
        redis_client: Optional[Any] = Depends(_get_redis_optional),
    ) -> None:
        tenant_id = db.info.get("tenant_id")
        if tenant_id is None:
            raise HTTPException(status_code=500, detail={"error": "tenant_missing"})

        sub = await get_tenant_subscription_cached(
            tenant_id=tenant_id,
            redis_client=redis_client,
            db=db,
        )

        status_value = sub.get("status")
        if status_value == SubscriptionStatusEnum.grace_period.value:
            raise HTTPException(
                status_code=402,
                detail={
                    "error": "account_read_only",
                    "status": status_value,
                    "grace_period_end": sub.get("grace_period_end"),
                    "message": "Conta em modo leitura por inadimplência. Regularize o pagamento.",
                },
            )

        if status_value in (SubscriptionStatusEnum.suspended.value, SubscriptionStatusEnum.cancelled.value):
            raise HTTPException(
                status_code=402,
                detail={
                    "error": "account_suspended",
                    "status": status_value,
                },
            )

    return _check


def require_quota(resource: str, increment: int = 1):
    """
    Verifica cotas ANTES de criar recursos.

    resource:
      - "leads"
      - "developments"
      - "users" (proxy: usuários distintos com token push ativo no tenant)
    """

    async def _check(
        db: AsyncSession = Depends(get_db),
        redis_client: Optional[Any] = Depends(_get_redis_optional),
    ) -> None:
        tenant_id = db.info.get("tenant_id")
        if tenant_id is None:
            raise HTTPException(status_code=500, detail={"error": "tenant_missing"})

        sub = await get_tenant_subscription_cached(
            tenant_id=tenant_id,
            redis_client=redis_client,
            db=db,
        )

        if resource == "leads":
            limit = sub.get("max_leads_per_month")
            used = sub.get("leads_used_current_month") or 0
            if limit is not None and limit != -1 and used + increment > limit:
                raise HTTPException(
                    status_code=402,
                    detail={
                        "error": "quota_exceeded",
                        "resource": "leads",
                        "leads_used": used,
                        "leads_limit": limit,
                        "upgrade_url": "https://app.nextgenimob.com.br/billing/upgrade",
                    },
                )

        elif resource == "developments":
            limit = sub.get("max_developments")
            if limit is not None and limit != -1:
                count_result = await db.execute(
                    select(func.count()).select_from(Development).where(
                        Development.deleted_at.is_(None),
                    )
                )
                active_devs = int(count_result.scalar() or 0)
                if active_devs + increment > limit:
                    raise HTTPException(
                        status_code=402,
                        detail={
                            "error": "quota_exceeded",
                            "resource": "developments",
                            "developments_active": active_devs,
                            "developments_limit": limit,
                        },
                    )

        elif resource == "users":
            limit = sub.get("max_active_users")
            if limit is not None and limit != -1:
                distinct_users = (
                    select(UserPushToken.user_id)
                    .where(
                        UserPushToken.tenant_id == tenant_id,
                        UserPushToken.is_active.is_(True),
                    )
                    .distinct()
                    .subquery()
                )
                count_result = await db.execute(select(func.count()).select_from(distinct_users))
                active_users = int(count_result.scalar() or 0)
                if active_users + increment > limit:
                    raise HTTPException(
                        status_code=402,
                        detail={
                            "error": "quota_exceeded",
                            "resource": "users",
                            "users_active": active_users,
                            "users_limit": limit,
                        },
                    )
        else:
            raise HTTPException(status_code=500, detail={"error": "quota_unknown_resource"})

    return _check


def require_any_features(feature_names: list[str]):
    """
    Variante do require_feature que aceita múltiplas features:
    libera se QUALQUER uma das features estiver presente no plano.
    """

    async def _check(
        db: AsyncSession = Depends(get_db),
        redis_client: Optional[Any] = Depends(_get_redis_optional),
    ) -> None:
        tenant_id = db.info.get("tenant_id")
        if tenant_id is None:
            raise HTTPException(status_code=500, detail={"error": "tenant_missing"})

        sub = await get_tenant_subscription_cached(
            tenant_id=tenant_id,
            redis_client=redis_client,
            db=db,
        )

        status_value = sub.get("status")
        if status_value == SubscriptionStatusEnum.suspended.value or status_value == SubscriptionStatusEnum.cancelled.value:
            raise HTTPException(
                status_code=402,
                detail={
                    "error": "account_suspended",
                    "status": status_value,
                },
            )

        if status_value == SubscriptionStatusEnum.grace_period.value:
            raise HTTPException(
                status_code=402,
                detail={
                    "error": "account_read_only",
                    "status": status_value,
                    "grace_period_end": sub.get("grace_period_end"),
                    "message": "Conta em modo leitura por inadimplência. Regularize o pagamento.",
                },
            )

        features_enabled = sub.get("features_enabled") or []
        if not any(f in features_enabled for f in feature_names):
            raise HTTPException(
                status_code=402,
                detail={
                    "error": "feature_not_in_plan",
                    "feature": feature_names[0] if feature_names else "unknown",
                    "current_plan": sub.get("plan_name"),
                    "upgrade_url": "https://app.nextgenimob.com.br/billing/upgrade",
                    "required_features": feature_names,
                },
            )

    return _check

