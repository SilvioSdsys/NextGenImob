"""
Tasks Celery do Billing (Módulo 0).

Regra crítica:
  - Celery workers são síncronos; NÃO usar asyncio.run.
"""

from __future__ import annotations

import logging
from datetime import datetime, timedelta, timezone

from sqlalchemy import select, update

from app.core.database import sync_session_factory
from app.models.billing import (
    CreditTransaction,
    CreditTypeEnum,
    CreditWallet,
    SubscriptionStatusEnum,
    TenantSubscription,
)
from app.workers.celery_app import celery_app

logger = logging.getLogger(__name__)


@celery_app.task(name="billing.reset_monthly_leads_counter", queue="default")
def reset_monthly_leads_counter() -> None:
    """Zera leads_used_current_month para tenants em status ativo/moderado."""
    with sync_session_factory() as db:
        db.execute(
            update(TenantSubscription).where(
                TenantSubscription.status.in_(
                    [
                        SubscriptionStatusEnum.active.value,
                        SubscriptionStatusEnum.past_due.value,
                        SubscriptionStatusEnum.grace_period.value,
                    ]
                )
            ).values(leads_used_current_month=0)
        )
        db.commit()
    logger.info("billing.reset_monthly_leads_counter: counters reset")


@celery_app.task(name="billing.add_monthly_included_credits", queue="default")
def add_monthly_included_credits(tenant_id: int) -> None:
    """
    Adiciona créditos incluídos do plano na carteira do tenant.

    Ledger: cria CreditTransaction para cada tipo recarregado.
    """
    with sync_session_factory() as db:
        sub = db.execute(
            select(TenantSubscription).where(TenantSubscription.tenant_id == tenant_id)
        ).scalar_one_or_none()
        if not sub:
            logger.warning("billing.add_monthly_included_credits: no subscription for tenant=%s", tenant_id)
            return

        plan = sub.plan
        if not plan:
            logger.warning("billing.add_monthly_included_credits: no plan for tenant=%s", tenant_id)
            return

        wallet = db.execute(
            select(CreditWallet).where(CreditWallet.tenant_id == tenant_id)
        ).scalar_one_or_none()
        if not wallet:
            logger.warning("billing.add_monthly_included_credits: no wallet for tenant=%s", tenant_id)
            return

        credit_map: dict[str, int] = {
            "whatsapp": plan.included_whatsapp_credits,
            "serasa": plan.included_serasa_credits,
            "signature": plan.included_signature_credits,
            "ocr": plan.included_ocr_credits,
            "ai": plan.included_ai_credits,
        }

        for credit_type, amount in credit_map.items():
            if amount <= 0:
                continue
            # wallet.<type>_credits
            current = getattr(wallet, f"{credit_type}_credits", 0)
            new_balance = current + amount
            setattr(wallet, f"{credit_type}_credits", new_balance)

            tx = CreditTransaction(
                tenant_id=tenant_id,
                user_id=None,
                credit_type=CreditTypeEnum(credit_type),
                amount=amount,
                balance_after=new_balance,
                reference_type="plan_included",
                reference_id=None,
                description=f"Recarga mensal (plano: {plan.name})",
            )
            db.add(tx)

        db.commit()

    logger.info("billing.add_monthly_included_credits: tenant=%s", tenant_id)


@celery_app.task(name="billing.check_grace_period_escalation", queue="default")
def check_grace_period_escalation() -> None:
    """
    Escala status por dias após current_period_end.

    Regra (MVP):
      - >= 60: cancelled
      - >= 10: suspended
      - >= 5 (se estava past_due): grace_period (+ grace_period_end)
      - < 5: mantém
    """
    now = datetime.now(timezone.utc)

    with sync_session_factory() as db:
        subs = db.execute(
            select(TenantSubscription).where(
                TenantSubscription.status.in_(
                    [
                        SubscriptionStatusEnum.past_due.value,
                        SubscriptionStatusEnum.grace_period.value,
                        SubscriptionStatusEnum.suspended.value,
                    ]
                )
            )
        ).scalars().all()

        touched: list[int] = []
        for sub in subs:
            if not sub.current_period_end:
                continue
            days_overdue = (now - sub.current_period_end).days

            if days_overdue >= 60:
                sub.status = SubscriptionStatusEnum.cancelled
                sub.cancelled_at = now
                touched.append(sub.tenant_id)
            elif days_overdue >= 10:
                sub.status = SubscriptionStatusEnum.suspended
                touched.append(sub.tenant_id)
            elif days_overdue >= 5 and sub.status == SubscriptionStatusEnum.past_due:
                sub.status = SubscriptionStatusEnum.grace_period
                sub.grace_period_end = sub.current_period_end + timedelta(days=10)
                touched.append(sub.tenant_id)

        db.commit()

    if touched:
        logger.info("billing.check_grace_period_escalation: touched tenants=%s", touched[:10])


@celery_app.task(name="billing.notify_payment_failed", queue="default")
def notify_payment_failed(tenant_id: int) -> None:
    """Notifica admin do tenant sobre falha de pagamento (stub)."""
    logger.warning("billing.notify_payment_failed: tenant=%s", tenant_id)

