"""
Tasks de automação: mudança de stage (audit, notificações).
Usado por finalize_sale e outros fluxos que alteram stage do lead.
"""
import logging

from app.workers.celery_app import celery_app

logger = logging.getLogger(__name__)


@celery_app.task(name="stage_changed", queue="default")
def stage_changed(
    lead_id: int,
    from_stage: str,
    to_stage: str,
    tenant_id: int,
    user_id: int = 0,
) -> None:
    """Registra mudança de stage (audit/log); pode acionar notificações no futuro."""
    logger.info(
        "stage_changed: lead_id=%s from=%s to=%s tenant_id=%s user_id=%s",
        lead_id,
        from_stage,
        to_stage,
        tenant_id,
        user_id,
    )
    # Aqui pode ser adicionado: escrita em tabela de auditoria, notificações, etc.
    return None
