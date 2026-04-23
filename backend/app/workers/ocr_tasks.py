"""
Task Celery run_ocr: Google Vision API + validação contra lead.
Modo mock quando GOOGLE_VISION_API_KEY está vazio.
"""
import difflib
import hashlib
import logging
import re
from datetime import datetime, timezone
from typing import Any

import httpx
from sqlalchemy import select

from app.core.config import settings
from app.core.database import SessionLocal
from app.core.encryption import decrypt_value
from app.models.document import Document
from app.models.lead import Lead
from app.models.notification import Notification, NotificationChannelEnum, NotificationStatusEnum, UserPushToken
from app.models.proposal import Proposal
from app.services.document_service import generate_read_presigned_url
from app.services.push_service import PushService
from app.workers.celery_app import celery_app

logger = logging.getLogger(__name__)


def _type_label(doc_type: str) -> str:
    labels = {
        "rg": "RG ou CNH",
        "cpf": "CPF",
        "income_proof": "comprovante de renda",
        "address_proof": "comprovante de residência",
        "fgts_statement": "extrato do FGTS",
        "bank_statement": "extrato bancário",
        "marriage_cert": "certidão de casamento",
        "other": "documento",
    }
    return labels.get(doc_type, "documento")


def _validate_against_lead(ocr_result: dict, lead: Lead | None) -> dict:
    """Compara campos OCR com lead. Retorna {"passed": bool, "reason": str | None}."""
    fields = ocr_result.get("fields") or {}
    ocr_name = (fields.get("name") or "").strip()
    ocr_cpf_raw = (fields.get("cpf_raw") or fields.get("cpf") or "").strip()
    if isinstance(ocr_cpf_raw, str) and not re.match(r"^\d{11}$", re.sub(r"\D", "", ocr_cpf_raw)):
        ocr_cpf_raw = re.sub(r"\D", "", ocr_cpf_raw)

    reasons = []

    if ocr_name and lead and lead.name:
        similarity = difflib.SequenceMatcher(
            None,
            ocr_name.lower(),
            lead.name.lower().strip(),
        ).ratio()
        if similarity < 0.80:
            reasons.append(f"Nome no documento ({ocr_name}) não confere com o cadastro.")

    if ocr_cpf_raw and lead and getattr(lead, "cpf_encrypted", None):
        try:
            lead_cpf = decrypt_value(lead.cpf_encrypted)
            if lead_cpf:
                lead_digits = "".join(c for c in lead_cpf if c.isdigit())
                ocr_digits = "".join(c for c in str(ocr_cpf_raw) if c.isdigit())
                if ocr_digits and lead_digits and ocr_digits != lead_digits:
                    reasons.append("CPF no documento não confere com o cadastrado.")
        except Exception:
            pass

    if reasons:
        return {"passed": False, "reason": " ".join(reasons)}
    return {"passed": True, "reason": None}


def _mock_ocr(doc_type: str, lead_name: str) -> dict:
    """OCR simulado para desenvolvimento (sem API key)."""
    return {
        "is_valid_doc": True,
        "confidence": 0.95,
        "fields": {
            "name": (lead_name or "Lead Teste").upper(),
            "cpf": "***mock***",
            "cpf_raw": None,
            "birth_date": "1985-01-01",
            "issuer": "SSP/SP",
            "issue_date": "2010-06-15",
            "doc_number": "12.345.678-9",
            "mock": True,
        },
        "raw_text": f"[MOCK OCR] {doc_type.upper()} - {lead_name}",
    }


def _call_google_vision(image_url: str, doc_type: str) -> dict:
    """Chama Google Vision API e extrai campos. Retorno: is_valid_doc, confidence, fields, raw_text."""
    if not settings.GOOGLE_VISION_API_KEY:
        return _mock_ocr(doc_type, "Lead")

    try:
        resp = httpx.post(
            f"https://vision.googleapis.com/v1/images:annotate?key={settings.GOOGLE_VISION_API_KEY}",
            json={
                "requests": [{
                    "image": {"source": {"imageUri": image_url}},
                    "features": [
                        {"type": "TEXT_DETECTION"},
                        {"type": "DOCUMENT_TEXT_DETECTION"},
                    ],
                }],
            },
            timeout=60.0,
        )
        resp.raise_for_status()
        data = resp.json()
    except Exception as e:
        logger.warning("google_vision_request_failed: %s", e)
        return {"is_valid_doc": False, "confidence": 0.0, "fields": {}, "raw_text": ""}

    annotations = data.get("responses", [{}])[0]
    full_text = annotations.get("fullTextAnnotation", {}).get("text", "")

    if not full_text:
        return {"is_valid_doc": False, "confidence": 0.0, "fields": {}, "raw_text": ""}

    cpf_pattern = r"\d{3}[\.\s]?\d{3}[\.\s]?\d{3}[-\.\s]?\d{2}"
    cpf_matches = re.findall(cpf_pattern, full_text)
    cpf_raw = re.sub(r"\D", cpf_matches[0]) if cpf_matches else None

    name = None
    for line in full_text.split("\n"):
        line = line.strip()
        if (
            len(line.split()) >= 2
            and line.isupper()
            and len(line) > 8
            and not re.search(r"\d", line)
        ):
            name = line.title()
            break

    found = sum([bool(cpf_raw), bool(name)])
    confidence = min(0.95, 0.4 + (found * 0.3))
    is_valid = bool(cpf_raw or (name and len(full_text) > 100))

    return {
        "is_valid_doc": is_valid,
        "confidence": confidence,
        "fields": {
            "name": name,
            "cpf": cpf_raw,
            "cpf_raw": cpf_raw,
            "birth_date": None,
            "issuer": None,
            "issue_date": None,
            "doc_number": None,
        },
        "raw_text": full_text[:500],
    }


@celery_app.task(
    name="run_ocr",
    queue="default",
    bind=True,
    max_retries=3,
    default_retry_delay=30,
    soft_time_limit=120,
    time_limit=150,
)
def run_ocr(self: Any, document_id: int) -> None:
    """Processa OCR do documento e atualiza status; notifica corretor se checklist completo."""
    db = SessionLocal()
    try:
        doc = db.get(Document, document_id)
        if not doc or doc.status != "uploaded":
            logger.warning("run_ocr: doc %s not found or wrong status", document_id)
            return

        doc.status = "processing"
        doc.ocr_status = "processing"
        doc.updated_at = datetime.now(timezone.utc)
        db.commit()

        try:
            read_url = generate_read_presigned_url(doc.s3_key)
        except Exception as e:
            logger.error("run_ocr presigned url: doc_id=%s error=%s", document_id, e)
            doc.ocr_status = "failed"
            doc.status = "rejected"
            doc.rejection_reason = "Falha no processamento automático. Por favor, tente reenviar o documento."
            db.commit()
            return

        # ④ SHA-256 do arquivo (calculado no Celery, não no endpoint confirm).
        # Usamos download_bytes (sync) do storage_service — Celery roda fora do event loop.
        from app.services.storage_service import download_bytes as storage_download

        file_bytes = storage_download(doc.s3_key)
        doc.file_hash = hashlib.sha256(file_bytes).hexdigest()
        db.commit()

        if settings.GOOGLE_VISION_API_KEY:
            ocr_result = _call_google_vision(read_url, doc.type)
        else:
            lead = db.get(Lead, doc.lead_id)
            ocr_result = _mock_ocr(doc.type, lead.name if lead else "Lead Teste")

        if not ocr_result.get("is_valid_doc"):
            doc.status = "rejected"
            doc.ocr_status = "done"
            doc.rejection_reason = (
                f"O documento enviado não parece ser um {_type_label(doc.type)}. "
                "Por favor, envie o documento correto."
            )
            db.commit()
            return

        lead = db.get(Lead, doc.lead_id)
        validation = _validate_against_lead(ocr_result, lead)

        safe_ocr_data = dict(ocr_result.get("fields") or {})
        safe_ocr_data.pop("cpf_raw", None)
        safe_ocr_data["cpf"] = "***masked***" if safe_ocr_data.get("cpf") else None

        doc.ocr_data = safe_ocr_data
        doc.ocr_confidence = ocr_result.get("confidence", 0.0)
        doc.ocr_status = "done"

        if validation["passed"]:
            doc.status = "validated"
        else:
            doc.status = "rejected"
            doc.rejection_reason = validation["reason"]

        db.commit()

        logger.info(
            "OCR completed: doc_id=%s, status=%s, confidence=%s, type=%s",
            document_id, doc.status, doc.ocr_confidence, doc.type,
        )

        if doc.status == "validated" and doc.proposal_id:
            result = db.execute(
                select(Document).where(
                    Document.proposal_id == doc.proposal_id,
                    Document.deleted_at.is_(None),
                )
            )
            all_docs = result.scalars().all()
            if all_docs and all(d.status == "validated" for d in all_docs):
                notify_broker_checklist_complete.delay(
                    proposal_id=doc.proposal_id,
                    tenant_id=doc.tenant_id,
                )

    except Exception as exc:
        logger.exception("run_ocr error: doc_id=%s", document_id)
        try:
            doc = db.get(Document, document_id)
            if doc:
                doc.ocr_status = "failed"
                doc.status = "rejected"
                doc.rejection_reason = (
                    "Falha no processamento automático. Por favor, tente reenviar o documento."
                )
                db.commit()
        except Exception:
            pass
        raise self.retry(exc=exc, countdown=30 * (self.request.retries + 1))
    finally:
        db.close()


@celery_app.task(name="notify_broker_checklist_complete", queue="notifications")
def notify_broker_checklist_complete(proposal_id: int, tenant_id: int) -> None:
    """Notifica o corretor que todos os documentos foram validados."""
    db = SessionLocal()
    try:
        proposal = db.get(Proposal, proposal_id)
        if not proposal:
            return

        result = db.execute(
            select(UserPushToken).where(
                UserPushToken.user_id == proposal.broker_id,
                UserPushToken.tenant_id == tenant_id,
                UserPushToken.is_active.is_(True),
            )
        )
        tokens = result.scalars().all()
        if not tokens:
            logger.warning("No push tokens for broker %s", proposal.broker_id)
            return

        payload = {
            "title": "Documentação completa ✅",
            "body": "Todos os documentos foram validados. Você já pode gerar o contrato.",
            "data": {
                "type": "checklist_complete",
                "proposal_id": proposal_id,
                "action_url": f"nextgenimob://proposals/{proposal_id}",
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
        logger.info("Checklist complete notification sent: proposal=%s", proposal_id)
    finally:
        db.close()


@celery_app.task(name="send_document_link_to_lead", queue="notifications")
def send_document_link_to_lead(
    lead_id: int,
    tenant_id: int,
    document_type_label: str,
    upload_url: str,
) -> None:
    """Envia link de upload ao lead via WhatsApp (e opcionalmente email)."""
    from app.services.zapi_service import ZAPIService

    db = SessionLocal()
    try:
        lead = db.get(Lead, lead_id)
        if not lead:
            return

        phone = None
        if getattr(lead, "phone_encrypted", None):
            phone = decrypt_value(lead.phone_encrypted)

        message = (
            f"Olá! Por favor envie seu documento: {document_type_label}. "
            f"Acesse o link para enviar: {upload_url}"
        )

        if phone:
            try:
                ZAPIService().send_text(phone, message)
            except Exception as e:
                logger.warning(
                    "send_document_link: whatsapp failed lead=%s error=%s",
                    lead_id,
                    e,
                )
        else:
            logger.info("send_document_link: lead %s has no phone", lead_id)

        # Email (SendGrid) — opcional. Se não houver integração configurada, segue fluxo.
        email = None
        if settings.SENDGRID_API_KEY and getattr(lead, "email_encrypted", None):
            try:
                email = decrypt_value(lead.email_encrypted)
            except Exception:
                email = None

        if email and settings.SENDGRID_API_KEY:
            try:
                import httpx

                subject = f"Envio de documento: {document_type_label}"
                html_body = (
                    f"<p>Olá {lead.name},</p>"
                    f"<p>Seu corretor solicitou o envio do documento: <b>{document_type_label}</b>.</p>"
                    f"<p><a href=\"{upload_url}\">Acesse o link para enviar</a></p>"
                    f"<p>O link expira em 7 dias.</p>"
                )
                httpx.post(
                    "https://api.sendgrid.com/v3/mail/send",
                    headers={"Authorization": f"Bearer {settings.SENDGRID_API_KEY}"},
                    json={
                        "personalizations": [
                            {"to": [{"email": email, "name": lead.name or ""}]}
                        ],
                        "from": {"email": "noreply@nextgenimob.com.br", "name": "NextGen Imob"},
                        "subject": subject,
                        "content": [{"type": "text/html", "value": html_body}],
                    },
                    timeout=15.0,
                )
            except Exception as e:
                logger.warning(
                    "send_document_link: email failed lead=%s error=%s",
                    lead_id,
                    e,
                )
    finally:
        db.close()
