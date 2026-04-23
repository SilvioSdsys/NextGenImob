"""Tarefas Celery — esteira de financiamento (notificações mock, completude, beat)."""
from __future__ import annotations

import logging
from datetime import datetime, timedelta, timezone

from sqlalchemy import func, select

from app.core.database import sync_session_factory
from app.workers.celery_app import celery_app

logger = logging.getLogger(__name__)


@celery_app.task(name="financing.notify_status_change")
def notify_financing_status_change(process_id: int, new_status: str, tenant_id: int) -> None:
    """
    Notifica cliente e gerente (mock: apenas logs).
    """
    status_messages = {
        "analise_banco": "Seus documentos foram enviados ao banco para análise.",
        "aprovado": "🎉 Seu financiamento foi aprovado pelo banco!",
        "aprovado_parcial": "Seu financiamento foi aprovado parcialmente. Fale com seu gerente.",
        "complementacao": "O banco solicitou documentos adicionais. Acesse o portal.",
        "reprovado": "O financiamento não foi aprovado. Entre em contato conosco.",
        "contrato_banco": "Aguardando assinatura do contrato com o banco.",
        "liberado": "🏠 Crédito liberado! Seu imóvel está garantido.",
    }

    message = status_messages.get(new_status)
    if not message:
        return

    with sync_session_factory() as db:
        db.info["tenant_id"] = tenant_id

        from app.models.contract import Customer
        from app.models.financing import FinancingProcess
        from app.models.lead import Lead

        process = db.get(FinancingProcess, process_id)
        if not process:
            return

        customer = db.get(Customer, process.customer_id)
        if not customer:
            return

        lead = db.get(Lead, customer.lead_id)
        lead_name = lead.name if lead else "Cliente"

        logger.info("[FINANCIAMENTO] WhatsApp para %s: %s", lead_name, message)

        if new_status in ("aprovado_parcial", "complementacao", "reprovado"):
            logger.warning(
                "[FINANCIAMENTO] ALERTA GERENTE: processo %s → %s",
                process_id,
                new_status,
            )


@celery_app.task(name="financing.check_document_completeness")
def check_document_completeness(process_id: int, tenant_id: int) -> None:
    """
    Se todos os documentos obrigatórios estão validados e o processo está em documentacao,
    avança para analise_banco.
    """
    with sync_session_factory() as db:
        db.info["tenant_id"] = tenant_id

        from app.models.financing import FinancingDocument, FinancingProcess, FinancingStatusEnum
        from app.services.financing_service import update_financing_status

        process = db.get(FinancingProcess, process_id)
        if not process or process.status != FinancingStatusEnum.documentacao:
            return

        pending_required = db.execute(
            select(func.count())
            .select_from(FinancingDocument)
            .where(
                FinancingDocument.process_id == process_id,
                FinancingDocument.is_required.is_(True),
                FinancingDocument.deleted_at.is_(None),
                FinancingDocument.status != "validated",
            )
        ).scalar()

        if pending_required == 0:
            update_financing_status(
                process_id=process_id,
                tenant_id=tenant_id,
                new_status="analise_banco",
                notes="Todos os documentos validados — enviado ao banco automaticamente.",
                updated_by=None,
                db=db,
            )
            logger.info(
                "[FINANCIAMENTO] Processo %s avançado para analise_banco automaticamente",
                process_id,
            )


@celery_app.task(name="financing.poll_bank_status")
def poll_bank_status() -> None:
    """Beat diário — stub até integração Caixa."""
    logger.info("[FINANCIAMENTO] Poll de status bancário executado (modo mock)")


@celery_app.task(name="financing.send_document_reminders")
def send_document_reminders() -> None:
    """Beat 2x/semana — lembretes mock para docs pendentes > 3 dias."""
    with sync_session_factory() as db:
        from app.models.financing import FinancingDocument, FinancingProcess, FinancingStatusEnum

        cutoff = datetime.now(timezone.utc) - timedelta(days=3)

        tenant_rows = db.execute(
            select(FinancingProcess.tenant_id)
            .where(
                FinancingProcess.status == FinancingStatusEnum.documentacao,
                FinancingProcess.updated_at < cutoff,
                FinancingProcess.deleted_at.is_(None),
            )
            .distinct()
        ).all()

        for (tid,) in tenant_rows:
            db.info["tenant_id"] = tid
            processes = db.execute(
                select(FinancingProcess).where(
                    FinancingProcess.tenant_id == tid,
                    FinancingProcess.status == FinancingStatusEnum.documentacao,
                    FinancingProcess.updated_at < cutoff,
                    FinancingProcess.deleted_at.is_(None),
                )
            ).scalars().all()

            for process in processes:
                pending_count = db.execute(
                    select(func.count())
                    .select_from(FinancingDocument)
                    .where(
                        FinancingDocument.process_id == process.id,
                        FinancingDocument.status == "pending",
                        FinancingDocument.is_required.is_(True),
                        FinancingDocument.deleted_at.is_(None),
                    )
                ).scalar()

                if pending_count and pending_count > 0:
                    logger.info(
                        "[FINANCIAMENTO] Lembrete: processo %s tem %s docs pendentes há > 3 dias",
                        process.id,
                        pending_count,
                    )
