"""
Tasks Celery: análise de crédito, finalize_sale, polling Clicksign, email boas-vindas.
"""
import logging
import uuid
from datetime import datetime, timedelta, timezone

from sqlalchemy import select

from app.core.config import settings
from app.core.database import SessionLocal
from app.core.encryption import decrypt_value, encrypt_value
from app.integrations.serasa import SerasaClient
from app.models.credit_check import CreditCheck
from app.models.notification import (
    Notification,
    NotificationChannelEnum,
    NotificationStatusEnum,
    UserPushToken,
)
from app.services.push_service import PushService
from app.workers.celery_app import celery_app

logger = logging.getLogger(__name__)


@celery_app.task(
    name="run_credit_check",
    queue="default",
    bind=True,
    max_retries=2,
    default_retry_delay=15,
    soft_time_limit=30,
)
def run_credit_check(self, credit_check_id: int) -> None:
    """Consulta score Serasa (ou mock) e atualiza CreditCheck."""
    db = SessionLocal()
    try:
        check = db.get(CreditCheck, credit_check_id)
        if not check or check.status != "pending":
            return
        check.status = "processing"
        db.commit()

        try:
            cpf_plain = decrypt_value(check.cpf_encrypted)
            cpf_digits = "".join(c for c in (cpf_plain or "") if c.isdigit())
            if len(cpf_digits) != 11:
                check.status = "failed"
                check.error_message = "CPF inválido"
                db.commit()
                return

            client = SerasaClient()
            result = client.query_cpf(cpf_digits)

            check.score = result["score"]
            check.risk_label = result["risk_label"]
            check.serasa_response = result["raw_response"]
            check.status = "done"
            check.consulted_at = datetime.now(timezone.utc)
            db.commit()

            logger.info(
                "Credit check done: id=%s, score=%s, risk=%s",
                credit_check_id,
                result["score"],
                result["risk_label"],
            )
            if result["risk_label"] in ("high", "very_high"):
                _notify_managers_credit_risk.delay(
                    credit_check_id=credit_check_id,
                    lead_id=check.lead_id,
                    tenant_id=check.tenant_id,
                    score=result["score"],
                    risk_label=result["risk_label"],
                )
        except Exception as exc:
            check.status = "failed"
            check.error_message = str(exc)[:500]
            db.commit()
            raise self.retry(exc=exc, countdown=15 * (self.request.retries + 1))
    finally:
        db.close()


@celery_app.task(name="_notify_managers_credit_risk", queue="notifications")
def _notify_managers_credit_risk(
    credit_check_id: int,
    lead_id: int,
    tenant_id: int,
    score: int,
    risk_label: str,
) -> None:
    """Notifica gerentes sobre risco de crédito alto."""
    db = SessionLocal()
    try:
        result = db.execute(
            select(UserPushToken).where(
                UserPushToken.tenant_id == tenant_id,
                UserPushToken.is_active.is_(True),
            )
        )
        tokens = result.scalars().all()
        if not tokens:
            return
        emoji = "⚠️" if risk_label == "high" else "🚨"
        label_pt = "Alto" if risk_label == "high" else "Muito Alto"
        payload = {
            "title": f"{emoji} Risco de Crédito {label_pt}",
            "body": f"Lead #{lead_id}: Score Serasa {score}. Verifique antes de gerar contrato.",
            "data": {
                "type": "credit_risk_alert",
                "lead_id": lead_id,
                "credit_check_id": credit_check_id,
                "action_url": f"nextgenimob://leads/{lead_id}",
            },
            "sound": "default",
            "priority": "high",
        }
        messages = [{"to": t.token, **payload} for t in tokens]
        PushService().send_expo_push(messages)
        for t in tokens:
            db.add(
                Notification(
                    tenant_id=tenant_id,
                    user_id=t.user_id,
                    channel=NotificationChannelEnum.push,
                    title=payload["title"],
                    body=payload["body"],
                    data=payload["data"],
                    status=NotificationStatusEnum.sent,
                )
            )
        db.commit()
    finally:
        db.close()


@celery_app.task(
    name="finalize_sale",
    queue="default",
    bind=True,
    max_retries=3,
    default_retry_delay=60,
    soft_time_limit=120,
)
def finalize_sale(self, contract_id: int) -> None:
    """Fechamento da venda: unit→sold, lead→won, Customer, notificações."""
    from app.models.contract import Contract, Customer
    from app.models.lead import Lead, LeadStageEnum
    from app.models.proposal import Proposal, ProposalStatusEnum
    from app.models.unit import Unit, UnitStatusEnum
    db = SessionLocal()
    try:
        contract = db.get(Contract, contract_id)
        if not contract:
            logger.error("finalize_sale: contract %s not found", contract_id)
            return

        existing = db.execute(
            select(Customer).where(Customer.contract_id == contract_id)
        ).scalars().first()
        if existing:
            logger.info("finalize_sale: already processed for contract %s", contract_id)
            return

        if contract.status != "fully_signed":
            logger.warning(
                "finalize_sale: contract %s status=%s",
                contract_id,
                contract.status,
            )
            return

        unit = db.get(Unit, contract.unit_id)
        lead = db.get(Lead, contract.lead_id)
        proposal = db.get(Proposal, contract.proposal_id)

        if unit:
            unit.status = UnitStatusEnum.sold
            unit.reserved_by = None
            unit.reserved_until = None
            unit.updated_at = datetime.now(timezone.utc)
        if lead:
            lead.stage = LeadStageEnum.won
            lead.updated_at = datetime.now(timezone.utc)
        if proposal:
            proposal.status = ProposalStatusEnum.won
            proposal.updated_at = datetime.now(timezone.utc)

        portal_token = uuid.uuid4().hex
        customer = Customer(
            tenant_id=contract.tenant_id,
            lead_id=contract.lead_id,
            contract_id=contract_id,
            portal_access_token=portal_token,
            created_by=0,
        )
        db.add(customer)
        db.commit()
        db.refresh(customer)

        from app.workers.automation_tasks import stage_changed

        stage_changed.delay(
            lead_id=contract.lead_id,
            # stage anterior aproximado antes do contrato: proposta aprovada
            from_stage="proposal",
            to_stage="won",
            tenant_id=contract.tenant_id,
            user_id=0,
        )

        logger.info(
            "Sale finalized: contract=%s, unit=%s→sold, lead=%s→won, customer=%s",
            contract_id,
            contract.unit_id,
            contract.lead_id,
            customer.id,
        )

        if unit:
            # Celery workers são síncronos. NÃO usar asyncio.run() aqui.
            # Publica diretamente no Redis Pub/Sub (redis-py síncrono),
            # e o FastAPI/inventory_manager fará o broadcast via subscriber.
            try:
                import json
                import redis as redis_sync

                r = redis_sync.from_url(
                    settings.REDIS_URL,
                    decode_responses=True,
                )
                payload = json.dumps(
                    {
                        "type": "unit_updated",
                        "unit_id": unit.id,
                        "development_id": unit.development_id,
                        "new_status": "sold",
                        "reserved_until": None,
                    },
                    default=str,
                )
                r.publish(f"inventory:{unit.development_id}", payload)
                try:
                    r.close()
                except Exception:
                    pass
            except Exception as e:
                logger.error("Redis publish failed in finalize_sale: %s", e)

        send_welcome_email.delay(customer.id)
        send_erp_webhook.delay(customer.id)
        _notify_sale_complete.delay(
            contract_id=contract_id,
            tenant_id=contract.tenant_id,
            lead_id=contract.lead_id,
            unit_number=unit.unit_number if unit else "?",
        )
    except Exception as exc:
        logger.exception("finalize_sale error: contract_id=%s", contract_id)
        raise self.retry(exc=exc, countdown=60 * (self.request.retries + 1))
    finally:
        db.close()


@celery_app.task(name="send_welcome_email", queue="notifications")
def send_welcome_email(customer_id: int) -> None:
    """Envia email de boas-vindas com link do portal (SendGrid ou mock)."""
    from app.models.contract import Customer
    from app.models.lead import Lead

    db = SessionLocal()
    try:
        customer = db.get(Customer, customer_id)
        if not customer:
            return
        lead = db.get(Lead, customer.lead_id)
        if not lead:
            return
        email = decrypt_value(lead.email_encrypted) if lead.email_encrypted else None
        if not email:
            logger.warning("send_welcome_email: no email for lead %s", customer.lead_id)
            return

        portal_url = f"{settings.APP_BASE_URL}/portal?token={customer.portal_access_token}"
        if settings.SENDGRID_API_KEY:
            _send_via_sendgrid(
                to_email=email,
                to_name=lead.name,
                subject="Bem-vindo(a) ao seu novo imóvel! 🏠",
                html_body=_welcome_email_html(lead.name, portal_url),
            )
        else:
            logger.info(
                "[MOCK Email] Welcome to %s*** | portal: %s",
                email[:3],
                portal_url,
            )
        customer.welcome_email_sent_at = datetime.now(timezone.utc)
        db.commit()
    finally:
        db.close()


def _send_via_sendgrid(
    to_email: str, to_name: str, subject: str, html_body: str
) -> None:
    import httpx
    httpx.post(
        "https://api.sendgrid.com/v3/mail/send",
        headers={"Authorization": f"Bearer {settings.SENDGRID_API_KEY}"},
        json={
            "personalizations": [{"to": [{"email": to_email, "name": to_name}]}],
            "from": {"email": "noreply@nextgenimob.com.br", "name": "NextGen Imob"},
            "subject": subject,
            "content": [{"type": "text/html", "value": html_body}],
        },
        timeout=15.0,
    )


def _welcome_email_html(name: str, portal_url: str) -> str:
    return f"""
    <div style="font-family:Arial,sans-serif;max-width:600px;margin:0 auto">
      <h2>Bem-vindo(a), {name}! 🏠</h2>
      <p>Seu contrato foi assinado. Parabéns pela compra!</p>
      <p><a href="{portal_url}" style="background:#2563eb;color:white;padding:12px 24px;
         border-radius:6px;text-decoration:none;display:inline-block;">Acessar Portal do Cliente</a></p>
      <p style="color:#666;font-size:12px">Se não solicitou este acesso, ignore este e-mail.</p>
    </div>
    """


@celery_app.task(
    name="send_erp_webhook",
    bind=True,
    max_retries=3,
    default_retry_delay=60,
    queue="default",
)
def send_erp_webhook(self, customer_id: int) -> None:
    """
    Envia dados da venda para ERPs configurados (Sienge/Omie/genérico).
    Retry com backoff 1m / 5m / 30m se alguma integração falhar.
    """
    from app.core.database import sync_session_factory
    from app.models.contract import Contract, Customer
    from app.models.erp import TenantERPConfig
    from app.models.lead import Lead
    from app.models.proposal import Proposal
    from app.models.unit import Unit
    from app.services.erp_service import RETRY_DELAYS, build_sale_payload, send_erp_webhook_sync

    with sync_session_factory() as db:
        customer = db.get(Customer, customer_id)
        if not customer:
            logger.error("send_erp_webhook: customer %s não encontrado", customer_id)
            return

        contract = db.get(Contract, customer.contract_id)
        lead = db.get(Lead, customer.lead_id) if customer.lead_id else None
        unit = db.get(Unit, contract.unit_id) if contract else None
        proposal = db.get(Proposal, contract.proposal_id) if contract else None

        result_cfgs = db.execute(
            select(TenantERPConfig).where(
                TenantERPConfig.tenant_id == customer.tenant_id,
                TenantERPConfig.is_active.is_(True),
                TenantERPConfig.sync_on_sale.is_(True),
                TenantERPConfig.deleted_at.is_(None),
            )
        )
        erp_configs = result_cfgs.scalars().all()

        if not erp_configs:
            logger.info(
                "[ERP] Nenhum ERP configurado para tenant %s — customer %s sem sync",
                customer.tenant_id,
                customer_id,
            )
            return

        attempt = self.request.retries + 1
        any_failed = False

        for erp_config in erp_configs:
            payload = build_sale_payload(
                customer=customer,
                contract=contract,
                lead=lead,
                unit=unit,
                proposal=proposal,
                erp_type=erp_config.erp_type,
                erp_config=erp_config.erp_config,
            )
            ok = send_erp_webhook_sync(
                erp_config=erp_config,
                payload=payload,
                customer_id=customer_id,
                contract_id=customer.contract_id,
                db=db,
                attempt=attempt,
            )
            if not ok:
                any_failed = True

        if not any_failed:
            fresh = db.get(Customer, customer_id)
            if fresh:
                fresh.erp_webhook_sent_at = datetime.now(timezone.utc)
                fresh.erp_webhook_response = {"ok": True, "attempt": attempt}
                db.add(fresh)
                db.commit()
            return

        if self.request.retries < self.max_retries:
            delay = RETRY_DELAYS[min(self.request.retries, len(RETRY_DELAYS) - 1)]
            logger.warning(
                "[ERP] Alguma integração falhou (customer=%s). Retry %s/%s em %ss",
                customer_id,
                self.request.retries + 1,
                self.max_retries,
                delay,
            )
            raise self.retry(countdown=delay)

        logger.error(
            "[ERP] Esgotadas tentativas de webhook ERP para customer=%s",
            customer_id,
        )


@celery_app.task(name="retry_failed_erp_syncs", queue="default")
def retry_failed_erp_syncs() -> None:
    """Beat diário: re-enfileira customer_ids com falha recente (48h, attempt >= 3)."""
    from datetime import timedelta

    from app.core.database import sync_session_factory
    from app.models.erp import ERPSyncLog, ERPSyncStatusEnum

    cutoff = datetime.now(timezone.utc) - timedelta(hours=48)
    with sync_session_factory() as db:
        failed = db.execute(
            select(ERPSyncLog).where(
                ERPSyncLog.status == ERPSyncStatusEnum.failed,
                ERPSyncLog.created_at >= cutoff,
                ERPSyncLog.attempt_number >= 3,
                ERPSyncLog.customer_id.isnot(None),
            )
        ).scalars().all()

        seen: set[int] = set()
        for log in failed:
            cid = log.customer_id
            if cid is None or cid in seen:
                continue
            seen.add(cid)
            send_erp_webhook.delay(cid)
            logger.info("[ERP] Re-retry enfileirado para customer %s", cid)


@celery_app.task(name="_notify_sale_complete", queue="notifications")
def _notify_sale_complete(
    contract_id: int, tenant_id: int, lead_id: int, unit_number: str
) -> None:
    """Notifica corretor/gerentes que a venda foi concluída."""
    db = SessionLocal()
    try:
        result = db.execute(
            select(UserPushToken).where(
                UserPushToken.tenant_id == tenant_id,
                UserPushToken.is_active.is_(True),
            )
        )
        tokens = result.scalars().all()
        if not tokens:
            return
        payload = {
            "title": "🏆 Venda concluída!",
            "body": f"Unidade {unit_number} vendida! Lead #{lead_id} marcado como ganho.",
            "data": {"type": "sale_complete", "contract_id": contract_id, "lead_id": lead_id},
            "sound": "default",
            "priority": "high",
        }
        messages = [{"to": t.token, **payload} for t in tokens]
        PushService().send_expo_push(messages)
        for t in tokens:
            db.add(
                Notification(
                    tenant_id=tenant_id,
                    user_id=t.user_id,
                    channel=NotificationChannelEnum.push,
                    title=payload["title"],
                    body=payload["body"],
                    data=payload["data"],
                    status=NotificationStatusEnum.sent,
                )
            )
        db.commit()
    finally:
        db.close()


@celery_app.task(name="poll_clicksign_envelopes", queue="default")
def poll_clicksign_envelopes() -> None:
    """Beat: fallback quando webhook Clicksign não chega."""
    from app.integrations.clicksign import ClicksignClient
    from app.models.contract import Contract

    client = ClicksignClient()
    if client.is_mock:
        return
    threshold = datetime.now(timezone.utc) - timedelta(minutes=30)
    db = SessionLocal()
    try:
        result = db.execute(
            select(Contract).where(
                Contract.status == "sent_for_signature",
                Contract.sent_for_signature_at < threshold,
                Contract.clicksign_envelope_id.isnot(None),
                Contract.deleted_at.is_(None),
            )
        )
        contracts = result.scalars().all()
        for contract in contracts:
            try:
                status_data = client.get_envelope_status(
                    contract.clicksign_envelope_id
                )
                if status_data["status"] == "closed":
                    contract.status = "fully_signed"
                    contract.fully_signed_at = datetime.now(timezone.utc)
                    db.commit()
                    finalize_sale.delay(contract.id)
                    logger.info(
                        "Clicksign poll: contract %s fully signed (webhook missed)",
                        contract.id,
                    )
            except Exception as e:
                logger.error("Clicksign poll error contract %s: %s", contract.id, e)
    finally:
        db.close()
