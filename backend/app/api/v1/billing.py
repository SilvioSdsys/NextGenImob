"""Billing API (Módulo 0): assinatura, créditos pay-per-use e webhook."""

from __future__ import annotations

import json
import logging
from datetime import datetime, timedelta, timezone
from typing import Any, Optional

from fastapi import APIRouter, Depends, HTTPException, Request, Query
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.database import get_db_public
from app.core.redis_client import get_redis
from app.core.rbac import CurrentUser, get_current_user, get_db, require_permission
from app.models.billing import (
    CreditTransaction,
    CreditTypeEnum,
    CreditWallet,
    SubscriptionStatusEnum,
    TenantSubscription,
)
from app.schemas.billing import (
    BillingInvoiceItem,
    BillingSubscriptionResponse,
    CreditBalanceResponse,
    CreditPurchaseRequest,
    CreditTransactionResponse,
    TenantBillingStatusResponse,
    UpgradeRequest,
)
from app.services.billing_service import (
    add_credits,
    get_tenant_subscription_cached,
    invalidate_subscription_cache,
)
from app.middleware.feature_access import require_feature

router = APIRouter(prefix="/billing", tags=["billing"])
logger = logging.getLogger(__name__)


def _stripe_event_to_payload(event: Any) -> dict:
    if isinstance(event, dict):
        return event
    if hasattr(event, "to_dict"):
        return event.to_dict()
    return dict(event)


@router.post("/webhook", summary="Webhook público de pagamento (Stripe/Asaas)", status_code=200)
async def billing_webhook(
    request: Request,
    db: AsyncSession = Depends(get_db_public),
):
    """
    Webhook público (sem JWT).

    - Com `STRIPE_WEBHOOK_SECRET`: valida assinatura via `stripe.Webhook.construct_event`.
    - Sem secret (dev/CI): aceita JSON bruto (`type`, `id`, `data.object`, ...).
    - Idempotência: Redis `SET NX billing:webhook:evt:{event_id}` (quando `id` presente).
    """
    raw_body = await request.body()
    webhook_secret = (settings.STRIPE_WEBHOOK_SECRET or "").strip()
    sig_header = request.headers.get(settings.STRIPE_WEBHOOK_SIGNATURE_HEADER, "") or request.headers.get(
        "stripe-signature", ""
    )

    if webhook_secret:
        try:
            import stripe
        except ImportError:
            raise HTTPException(
                status_code=501,
                detail={"error": "stripe_not_installed", "message": "Instale o pacote stripe"},
            )
        try:
            event = stripe.Webhook.construct_event(raw_body, sig_header, webhook_secret)
        except stripe.error.SignatureVerificationError:
            raise HTTPException(status_code=400, detail="Invalid signature")
        except Exception:
            logger.exception("billing_webhook: falha ao validar payload Stripe")
            raise HTTPException(status_code=400, detail="Invalid webhook payload")
        payload = _stripe_event_to_payload(event)
    else:
        try:
            text = raw_body.decode("utf-8") if isinstance(raw_body, (bytes, bytearray)) else raw_body
            payload = json.loads(text)
        except Exception:
            raise HTTPException(status_code=400, detail="Invalid JSON payload")

    event_id = payload.get("id")
    event_type = payload.get("type") or payload.get("event_type")
    data_obj = (payload.get("data") or {}).get("object") or payload.get("data") or {}

    if not event_type:
        return {"received": True}

    # Idempotência (evita reprocessar o mesmo event.id)
    if event_id:
        try:
            r = await get_redis()
            got = await r.set(
                f"billing:webhook:evt:{event_id}",
                "1",
                nx=True,
                ex=7 * 24 * 3600,
            )
            if not got:
                return {"received": True, "duplicate": True}
        except Exception:
            logger.debug("billing_webhook: Redis idempotency skip", exc_info=True)

    # Stripe subscription id (invoice vs subscription)
    stripe_sub_id = data_obj.get("subscription")
    if not stripe_sub_id and isinstance(data_obj.get("items"), dict):
        items = data_obj.get("items") or {}
        rows = items.get("data") or []
        if rows and isinstance(rows[0], dict):
            stripe_sub_id = rows[0].get("subscription")
    if not stripe_sub_id:
        stripe_sub_id = data_obj.get("id") or data_obj.get("customer_subscription")
    if not stripe_sub_id:
        return {"received": True}

    result = await db.execute(
        select(TenantSubscription).where(
            TenantSubscription.stripe_subscription_id == str(stripe_sub_id)
        )
    )
    sub = result.scalar_one_or_none()
    if not sub:
        return {"received": True}

    now = datetime.now(timezone.utc)

    def _status_val(s: Any) -> str:
        return s.value if hasattr(s, "value") else str(s)

    if event_type == "invoice.payment_succeeded":
        sub.status = SubscriptionStatusEnum.active
        sub.grace_period_end = None
        lines = data_obj.get("lines") or {}
        line_data = (lines.get("data") or [{}])[0] if isinstance(lines, dict) else {}
        period_end = (line_data.get("period") or {}).get("end") if isinstance(line_data, dict) else None
        if period_end:
            sub.current_period_end = datetime.fromtimestamp(int(period_end), tz=timezone.utc)
        sub.current_period_start = now

        from app.workers.billing_tasks import add_monthly_included_credits

        add_monthly_included_credits.delay(sub.tenant_id)

    elif event_type == "invoice.payment_failed":
        if _status_val(sub.status) == SubscriptionStatusEnum.active.value:
            sub.status = SubscriptionStatusEnum.past_due
        from app.workers.billing_tasks import notify_payment_failed

        notify_payment_failed.delay(sub.tenant_id)

    elif event_type == "customer.subscription.updated":
        if data_obj.get("cancel_at_period_end"):
            sub.cancel_at_period_end = True

    elif event_type == "customer.subscription.deleted":
        sub.status = SubscriptionStatusEnum.cancelled
        sub.cancelled_at = now

    await db.commit()

    try:
        redis = await get_redis()
        await invalidate_subscription_cache(sub.tenant_id, redis)
    except Exception:
        pass

    return {"received": True}


@router.get("/subscription", response_model=BillingSubscriptionResponse)
async def get_subscription(
    user: CurrentUser = Depends(require_permission("billing:read")),
    db: AsyncSession = Depends(get_db),
):
    # Cache pode falhar; fallback DB.
    try:
        redis = await get_redis()
    except Exception:
        redis = None

    tenant_id = user.tenant_id
    sub_data = await get_tenant_subscription_cached(
        tenant_id=tenant_id,
        redis_client=redis,
        db=db,
    )

    # Busca a assinatura no DB para preencher campos de período.
    sub_res = await db.execute(
        select(TenantSubscription).where(TenantSubscription.tenant_id == tenant_id)
    )
    sub_obj = sub_res.scalar_one_or_none()
    if not sub_obj:
        raise HTTPException(status_code=404, detail={"error": "subscription_not_found"})

    # Monta response conforme schema
    grace_end = sub_data.get("grace_period_end")
    grace_dt = datetime.fromisoformat(grace_end) if grace_end else None

    show_banner = sub_data.get("status") in (
        SubscriptionStatusEnum.past_due.value,
        SubscriptionStatusEnum.grace_period.value,
        SubscriptionStatusEnum.suspended.value,
        SubscriptionStatusEnum.cancelled.value,
    )

    return BillingSubscriptionResponse(
        status=sub_data.get("status"),
        plan_name=sub_data.get("plan_name"),
        price_monthly_brl=sub_data.get("price_monthly_brl") or 0.0,
        current_period_start=sub_obj.current_period_start,
        current_period_end=sub_obj.current_period_end,
        grace_period_end=grace_dt,
        cancel_at_period_end=bool(sub_obj.cancel_at_period_end),
        leads_used_current_month=sub_data.get("leads_used_current_month") or 0,
        leads_limit=sub_data.get("max_leads_per_month") or -1,
        features_enabled=sub_data.get("features_enabled") or [],
        show_payment_banner=show_banner,
    )


@router.get("/tenant-billing-status", response_model=TenantBillingStatusResponse)
async def get_tenant_billing_status(
    user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    Estado mínimo de billing para qualquer usuário autenticado do tenant.
    Usado pelo layout (banner de inadimplência / bloqueio) sem exigir billing:read.
    """
    try:
        redis = await get_redis()
    except Exception:
        redis = None

    tenant_id = user.tenant_id
    try:
        sub_data = await get_tenant_subscription_cached(
            tenant_id=tenant_id,
            redis_client=redis,
            db=db,
        )
    except ValueError:
        raise HTTPException(status_code=404, detail={"error": "subscription_not_found"})

    sub_res = await db.execute(select(TenantSubscription).where(TenantSubscription.tenant_id == tenant_id))
    sub_obj = sub_res.scalar_one_or_none()
    if not sub_obj:
        raise HTTPException(status_code=404, detail={"error": "subscription_not_found"})

    grace_end = sub_data.get("grace_period_end")
    grace_dt = datetime.fromisoformat(grace_end) if grace_end else None

    show_banner = sub_data.get("status") in (
        SubscriptionStatusEnum.past_due.value,
        SubscriptionStatusEnum.grace_period.value,
        SubscriptionStatusEnum.suspended.value,
        SubscriptionStatusEnum.cancelled.value,
    )

    return TenantBillingStatusResponse(
        status=sub_data.get("status"),
        grace_period_end=grace_dt,
        show_payment_banner=show_banner,
    )


@router.get("/credits", response_model=CreditBalanceResponse)
async def get_credits(
    _: None = Depends(require_feature("whatsapp")),
    user: CurrentUser = Depends(require_permission("billing:read")),
    db: AsyncSession = Depends(get_db),
):
    res = await db.execute(
        select(CreditWallet).where(CreditWallet.tenant_id == user.tenant_id)
    )
    wallet = res.scalar_one_or_none()
    if not wallet:
        raise HTTPException(status_code=404, detail={"error": "wallet_not_found"})
    return CreditBalanceResponse.model_validate(wallet)


@router.get("/credits/history", response_model=list[CreditTransactionResponse])
async def get_credits_history(
    user: CurrentUser = Depends(require_permission("billing:read")),
    db: AsyncSession = Depends(get_db),
    credit_type: Optional[CreditTypeEnum] = Query(None),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
):
    q = select(CreditTransaction).where(CreditTransaction.tenant_id == user.tenant_id)
    if credit_type:
        q = q.where(CreditTransaction.credit_type == credit_type)
    q = q.order_by(CreditTransaction.created_at.desc()).limit(limit).offset(offset)
    res = await db.execute(q)
    items = res.scalars().all()
    return [CreditTransactionResponse.model_validate(x) for x in items]


@router.post("/upgrade")
async def upgrade_plan(
    body: UpgradeRequest,
    user: CurrentUser = Depends(require_permission("billing:manage")),
):
    # Stripe mock (sem side effects)
    if not settings.STRIPE_SECRET_KEY:
        return {
            "checkout_url": f"https://checkout.stripe.com/mock?plan={body.plan_name}",
            "mock": True,
        }
    raise HTTPException(status_code=501, detail="Stripe não configurado neste ambiente")


@router.post("/cancel")
async def cancel_subscription(
    user: CurrentUser = Depends(require_permission("billing:manage")),
    db: AsyncSession = Depends(get_db),
    redis=Depends(get_redis),
):
    result = await db.execute(
        select(TenantSubscription).where(TenantSubscription.tenant_id == user.tenant_id)
    )
    sub = result.scalar_one_or_none()
    if not sub:
        raise HTTPException(status_code=404, detail={"error": "subscription_not_found"})
    sub.cancel_at_period_end = True
    await db.commit()
    await invalidate_subscription_cache(user.tenant_id, redis)
    return {"message": "Cancelamento agendado para o fim do período", "period_end": sub.current_period_end}


@router.get("/invoices", response_model=list[BillingInvoiceItem])
async def get_invoices(
    user: CurrentUser = Depends(require_permission("billing:read")),
    db: AsyncSession = Depends(get_db),
):
    """
    Histórico de faturas do tenant.
    Sem Stripe configurado: retorna faturas mock (últimos 3 meses) para não quebrar a UX.
    """
    if not (settings.STRIPE_SECRET_KEY or "").strip():
        now = datetime.now(timezone.utc)
        return [
            BillingInvoiceItem(
                id=f"inv_mock_{i}",
                amount_brl=297.00,
                status="paid" if i > 0 else "open",
                due_date=now - timedelta(days=30 * i),
                paid_at=(now - timedelta(days=30 * i - 2)) if i > 0 else None,
                invoice_url=None,
                mock=True,
            )
            for i in range(3)
        ]

    result = await db.execute(
        select(TenantSubscription).where(TenantSubscription.tenant_id == user.tenant_id)
    )
    sub = result.scalar_one_or_none()
    if not sub or not sub.stripe_customer_id:
        return []

    raise HTTPException(
        status_code=501,
        detail="Stripe não configurado para listagem de faturas neste ambiente",
    )


@router.post("/credits/purchase")
async def purchase_credits(
    body: CreditPurchaseRequest,
    user: CurrentUser = Depends(require_permission("billing:manage")),
    db: AsyncSession = Depends(get_db),
):
    """
    Compra de pacote de créditos. Modo dev (sem STRIPE_SECRET_KEY): credita saldo diretamente.
    """
    packages: dict[str, list[int]] = {
        "whatsapp": [100, 500, 2000],
        "serasa": [10, 50, 200],
        "signature": [5, 20, 100],
        "ocr": [20, 100, 500],
        "ai": [50, 200, 1000],
    }

    if body.credit_type not in packages:
        raise HTTPException(status_code=422, detail="Tipo de crédito inválido")
    if body.amount not in packages[body.credit_type]:
        raise HTTPException(
            status_code=422,
            detail=f"Pacote inválido. Disponíveis: {packages[body.credit_type]}",
        )

    try:
        ct = CreditTypeEnum(body.credit_type)
    except ValueError:
        raise HTTPException(status_code=422, detail="Tipo de crédito inválido")

    if not (settings.STRIPE_SECRET_KEY or "").strip():
        new_balance = await add_credits(
            tenant_id=user.tenant_id,
            credit_type=ct,
            amount=body.amount,
            description=f"Compra mock: {body.amount} créditos {body.credit_type}",
            db=db,
        )
        try:
            redis = await get_redis()
            await invalidate_subscription_cache(user.tenant_id, redis)
        except Exception:
            logger.debug("invalidate_subscription_cache após purchase_credits", exc_info=True)
        return {
            "message": f"{body.amount} créditos {body.credit_type} adicionados",
            "new_balance": new_balance,
            "mock": True,
        }

    raise HTTPException(status_code=501, detail="Stripe não configurado neste ambiente")

