"""
Endpoints Super Admin — visíveis apenas para role super_admin (ou permissão super_admin).
Consultas cross-tenant (não filtradas pelo isolamento de modelos de domínio).
"""

from __future__ import annotations

import logging
from datetime import datetime, timedelta, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import and_, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.audit import audit_log
from app.core.redis_client import get_redis
from app.core.rbac import CurrentUser, get_db, require_super_admin
from app.models.billing import CreditTypeEnum, SubscriptionPlan, SubscriptionStatusEnum, TenantSubscription
from app.models.tenant import Tenant
from app.schemas.billing import SuperAdminTenantResponse, TenantOverrideRequest
from app.services.billing_service import add_credits, invalidate_subscription_cache

router = APIRouter(prefix="/admin", tags=["super-admin"])
logger = logging.getLogger(__name__)


def _session_dialect_name(db: AsyncSession) -> str:
    return db.sync_session.get_bind().dialect.name


def _status_key(status: object) -> str:
    return status.value if hasattr(status, "value") else str(status)


@router.get("/tenants", response_model=list[SuperAdminTenantResponse])
async def list_tenants(
    db: AsyncSession = Depends(get_db),
    _: CurrentUser = Depends(require_super_admin),
    status_filter: Optional[str] = None,
    search: Optional[str] = None,
    limit: int = Query(50, le=200),
    offset: int = Query(0, ge=0),
):
    q = (
        select(
            Tenant.id,
            Tenant.name,
            Tenant.created_at,
            TenantSubscription.status,
            TenantSubscription.leads_used_current_month,
            TenantSubscription.current_period_end,
            TenantSubscription.grace_period_end,
            SubscriptionPlan.name.label("plan_name"),
            SubscriptionPlan.price_monthly_brl,
            SubscriptionPlan.max_leads_per_month,
        )
        .join(TenantSubscription, TenantSubscription.tenant_id == Tenant.id)
        .join(SubscriptionPlan, SubscriptionPlan.id == TenantSubscription.plan_id)
    )

    if status_filter:
        try:
            st = SubscriptionStatusEnum(status_filter)
        except ValueError:
            raise HTTPException(status_code=422, detail="status_filter inválido")
        q = q.where(TenantSubscription.status == st)
    if search:
        q = q.where(Tenant.name.ilike(f"%{search}%"))

    q = q.order_by(Tenant.created_at.desc()).limit(limit).offset(offset)
    result = await db.execute(q)
    rows = result.mappings().all()
    return [
        SuperAdminTenantResponse(
            id=int(r["id"]),
            name=r["name"],
            status=r["status"],
            plan_name=r["plan_name"],
            price_monthly_brl=float(r["price_monthly_brl"]),
            leads_used_current_month=int(r["leads_used_current_month"]),
            max_leads_per_month=int(r["max_leads_per_month"]),
            current_period_end=r["current_period_end"],
            grace_period_end=r["grace_period_end"],
            created_at=r["created_at"],
        )
        for r in rows
    ]


@router.get("/metrics")
async def get_global_metrics(
    db: AsyncSession = Depends(get_db),
    _: CurrentUser = Depends(require_super_admin),
):
    now = datetime.now(timezone.utc)
    thirty_days_ago = now - timedelta(days=30)

    mrr_result = await db.execute(
        select(func.coalesce(func.sum(SubscriptionPlan.price_monthly_brl), 0))
        .select_from(TenantSubscription)
        .join(SubscriptionPlan, SubscriptionPlan.id == TenantSubscription.plan_id)
        .where(TenantSubscription.status == SubscriptionStatusEnum.active)
    )
    mrr = float(mrr_result.scalar() or 0)

    status_result = await db.execute(
        select(TenantSubscription.status, func.count().label("count")).group_by(TenantSubscription.status)
    )
    status_counts: dict[str, int] = {}
    for row in status_result:
        status_counts[_status_key(row.status)] = int(row.count)

    new_result = await db.execute(select(func.count()).select_from(Tenant).where(Tenant.created_at >= thirty_days_ago))
    new_30d = int(new_result.scalar() or 0)

    churned_result = await db.execute(
        select(func.count())
        .select_from(TenantSubscription)
        .where(
            and_(
                TenantSubscription.cancelled_at.is_not(None),
                TenantSubscription.cancelled_at >= thirty_days_ago,
                TenantSubscription.status == SubscriptionStatusEnum.cancelled,
            )
        )
    )
    churned_30d = int(churned_result.scalar() or 0)

    active_count = status_counts.get(SubscriptionStatusEnum.active.value, 0)
    denom = active_count + churned_30d
    churn_rate = (churned_30d / denom * 100) if denom > 0 else 0.0

    leads_result = await db.execute(select(func.coalesce(func.sum(TenantSubscription.leads_used_current_month), 0)))
    leads_month = int(leads_result.scalar() or 0)

    plan_dist_result = await db.execute(
        select(SubscriptionPlan.name, func.count().label("count"))
        .join(TenantSubscription, TenantSubscription.plan_id == SubscriptionPlan.id)
        .where(TenantSubscription.status != SubscriptionStatusEnum.cancelled)
        .group_by(SubscriptionPlan.name)
    )
    plan_distribution = {row.name: int(row.count) for row in plan_dist_result}

    tenants_total = sum(status_counts.values())

    return {
        "mrr_brl": mrr,
        "tenants_total": tenants_total,
        "tenants_active": status_counts.get(SubscriptionStatusEnum.active.value, 0),
        "tenants_past_due": status_counts.get(SubscriptionStatusEnum.past_due.value, 0),
        "tenants_grace_period": status_counts.get(SubscriptionStatusEnum.grace_period.value, 0),
        "tenants_suspended": status_counts.get(SubscriptionStatusEnum.suspended.value, 0),
        "tenants_new_30d": new_30d,
        "tenants_churned_30d": churned_30d,
        "churn_rate_30d": round(churn_rate, 2),
        "leads_total_month": leads_month,
        "plan_distribution": plan_distribution,
    }


@router.post("/tenants/{tenant_id}/override")
async def override_tenant(
    tenant_id: int,
    request: TenantOverrideRequest,
    db: AsyncSession = Depends(get_db),
    user: CurrentUser = Depends(require_super_admin),
):
    q = select(TenantSubscription).where(TenantSubscription.tenant_id == tenant_id)
    # SQLite em testes: FOR UPDATE pode interferir no commit da transação.
    if _session_dialect_name(db) != "sqlite":
        q = q.with_for_update()
    result = await db.execute(q)
    sub = result.scalar_one_or_none()
    if not sub:
        raise HTTPException(status_code=404, detail="Tenant sem assinatura")

    now = datetime.now(timezone.utc)
    params = request.params or {}

    if request.action == "extend_grace_period":
        days_raw = params.get("days", 5)
        try:
            days = int(days_raw)
        except (TypeError, ValueError):
            days = 5
        base = sub.grace_period_end or now
        sub.grace_period_end = base + timedelta(days=days)
        sub.status = SubscriptionStatusEnum.grace_period

    elif request.action == "add_credits":
        try:
            credit_type = CreditTypeEnum(str(params["credit_type"]))
            amount = int(params["amount"])
        except (KeyError, TypeError, ValueError) as e:
            raise HTTPException(status_code=422, detail=f"params credit_type/amount inválidos: {e}") from e
        await add_credits(
            tenant_id=tenant_id,
            credit_type=credit_type,
            amount=amount,
            description=f"Override super admin: +{amount} {credit_type.value} — {request.reason[:200]}",
            db=db,
        )

    elif request.action == "change_plan":
        plan_name = params.get("plan_name")
        if not plan_name:
            raise HTTPException(status_code=422, detail="params.plan_name obrigatório")
        plan_result = await db.execute(select(SubscriptionPlan).where(SubscriptionPlan.name == str(plan_name)))
        plan = plan_result.scalar_one_or_none()
        if not plan:
            raise HTTPException(status_code=404, detail=f"Plano '{plan_name}' não encontrado")
        sub.plan_id = plan.id

    elif request.action == "reactivate":
        sub.status = SubscriptionStatusEnum.active
        sub.grace_period_end = None
        sub.current_period_start = now
        sub.current_period_end = now + timedelta(days=30)

    else:
        raise HTTPException(status_code=422, detail=f"Ação inválida: {request.action}")

    # SQLite (testes): PK BigInteger em audit_logs_imob não autoincrementa como no PG — evita corromper a sessão.
    if _session_dialect_name(db) != "sqlite":
        await audit_log(
            action="super_admin_tenant_override",
            tenant_id=tenant_id,
            db=db,
            user_id=user.user_id,
            result="success",
            extra={
                "override_action": request.action,
                "reason": request.reason,
                "params": params,
            },
        )

    try:
        redis = await get_redis()
        await invalidate_subscription_cache(tenant_id, redis)
    except Exception:
        logger.debug("invalidate_subscription_cache após override", exc_info=True)

    return {"message": f"Override '{request.action}' aplicado para tenant {tenant_id}"}
