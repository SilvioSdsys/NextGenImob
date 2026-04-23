"""Tarefas Celery — retenção e alertas LGPD."""
from __future__ import annotations

import logging
from datetime import datetime, timedelta, timezone

from sqlalchemy import exists, select

from app.core.database import sync_session_factory
from app.workers.celery_app import celery_app

logger = logging.getLogger(__name__)


@celery_app.task(name="lgpd.purge_expired_lead_data")
def purge_expired_lead_data() -> None:
    """
    Anual (1º jan 02:00): anonimiza leads não convertidos com > 2 anos.
    Ignora leads com Customer (retenção 10 anos).
    """
    from app.models.contract import Customer
    from app.models.lead import Lead, LeadStageEnum
    from app.services.lgpd_service import ANONYMIZED, anonymize_lead_personal_data

    cutoff = datetime.now(timezone.utc) - timedelta(days=730)

    with sync_session_factory() as db:
        subq = exists(
            select(Customer.id).where(
                Customer.lead_id == Lead.id,
                Customer.deleted_at.is_(None),
            )
        )
        expired = db.execute(
            select(Lead.id, Lead.tenant_id).where(
                Lead.created_at < cutoff,
                Lead.stage != LeadStageEnum.won,
                Lead.name != ANONYMIZED,
                Lead.deleted_at.is_(None),
                ~subq,
            )
        ).fetchall()

        count = 0
        for lead_id, tenant_id in expired:
            try:
                db.info["tenant_id"] = tenant_id
                anonymize_lead_personal_data(int(lead_id), int(tenant_id), 0, db)
                count += 1
            except Exception as e:
                logger.error("[LGPD] Erro ao anonimizar lead %s: %s", lead_id, e)

        logger.info("[LGPD] Purge anual: %s leads anonimizados", count)


@celery_app.task(name="lgpd.alert_pending_requests")
def alert_pending_requests() -> None:
    """Diário 08:00: alerta solicitações pendentes há > 5 dias."""
    from app.models.lgpd import LGPDRequest

    alert_cutoff = datetime.now(timezone.utc) - timedelta(days=5)

    with sync_session_factory() as db:
        pending = db.execute(
            select(LGPDRequest).where(
                LGPDRequest.status == "pending",
                LGPDRequest.created_at < alert_cutoff,
            )
        ).scalars().all()

        if pending:
            logger.warning(
                "[LGPD] %s solicitação(ões) pendente(s) há > 5 dias. Prazo legal: 15 dias úteis.",
                len(pending),
            )
