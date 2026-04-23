"""Router de documentos: autenticado (checklist, validate, reject) e público (upload-url, confirm)."""

# TODO: Vol. 6, Seção 3.4 — antivírus scan antes de aceitar upload:
# Integrar clamd (python-clamd) na Celery task de OCR, antes de processar o arquivo.
# pip install python-clamd
# Rejeitar arquivo e notificar corretor se vírus detectado.

import logging
from datetime import datetime, timedelta, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.redis_client import get_redis
from app.core.database import get_db_public
from app.core.rbac import CurrentUser, get_db, require_permission
from app.models.document import Document
from app.schemas.document import (
    ChecklistResponse,
    ConfirmUploadRequest,
    DocumentCreate,
    DocumentRejectRequest,
    DocumentResponse,
    DocumentValidateRequest,
    OcrStatusResponse,
    SendLinkResponse,
    UploadUrlRequest,
    UploadUrlResponse,
)
from app.services.document_service import (
    check_checklist_complete,
    confirm_upload,
    create_document_for_checklist,
    generate_read_presigned_url,
    get_presigned_upload_url,
)
from app.services.billing_service import debit_credits
from app.models.billing import (
    CreditTypeEnum,
    CreditWallet,
    SubscriptionStatusEnum,
    TenantSubscription,
)

router = APIRouter(prefix="/documents", tags=["documents"])
logger = logging.getLogger(__name__)


def _to_response(doc: Document, include_read_url: bool = False) -> DocumentResponse:
    read_url = None
    if include_read_url and doc.s3_key and doc.status not in ("pending",):
        try:
            read_url = generate_read_presigned_url(doc.s3_key)
        except Exception:
            pass
    return DocumentResponse(
        id=doc.id,
        lead_id=doc.lead_id,
        proposal_id=doc.proposal_id,
        type=doc.type,
        file_name=doc.file_name,
        file_size_kb=doc.file_size_kb,
        file_hash=doc.file_hash,
        mime_type=doc.mime_type,
        status=doc.status,
        ocr_status=doc.ocr_status,
        ocr_data=doc.ocr_data,
        ocr_confidence=float(doc.ocr_confidence) if doc.ocr_confidence else None,
        rejection_reason=doc.rejection_reason,
        uploaded_by_lead=doc.uploaded_by_lead,
        validated_by=doc.validated_by,
        validated_at=doc.validated_at,
        created_at=doc.created_at,
        read_url=read_url,
    )


async def _get_doc_for_tenant(
    document_id: int, tenant_id: int, db: AsyncSession
) -> Document:
    result = await db.execute(
        select(Document).where(
            Document.id == document_id,
            Document.tenant_id == tenant_id,
            Document.deleted_at.is_(None),
        )
    )
    doc = result.scalar_one_or_none()
    if not doc:
        raise HTTPException(status_code=404, detail={"error": "document_not_found"})
    return doc


async def _check_rate_limit(token: str, limit: int = 10, window_seconds: int = 60) -> None:
    r = await get_redis()
    try:
        key = f"ratelimit:upload:{token}"
        count = await r.incr(key)
        if count == 1:
            await r.expire(key, window_seconds)
        if count > limit:
            raise HTTPException(
                status_code=429,
                detail={"error": "rate_limit_exceeded", "retry_after_seconds": window_seconds},
            )
    except HTTPException:
        raise
    except Exception:
        # Se Redis estiver indisponível, não quebrar o upload.
        # (Rate limit deixa de funcionar, mas o fluxo continua.)
        return


def _type_label_pt(doc_type: str) -> str:
    labels = {
        "rg": "RG/CNH",
        "cpf": "CPF",
        "income_proof": "Comprovante de Renda",
        "address_proof": "Comprovante de Residência",
        "fgts_statement": "Extrato do FGTS",
        "bank_statement": "Extrato Bancário",
        "marriage_cert": "Certidão de Casamento",
        "other": "Documento",
    }
    return labels.get(doc_type, "Documento")


# ---------- Autenticados ----------

@router.post("/", response_model=DocumentResponse, status_code=201)
async def create_document(
    body: DocumentCreate,
    user: CurrentUser = Depends(require_permission("proposals:read")),
    db: AsyncSession = Depends(get_db),
):
    """Cria documento no checklist da proposta. Gera upload_token para enviar ao lead."""
    doc = await create_document_for_checklist(
        lead_id=body.lead_id,
        proposal_id=body.proposal_id,
        doc_type=body.type,
        tenant_id=user.tenant_id,
        created_by=user.user_id,
        db=db,
    )
    return _to_response(doc)


@router.get("/checklist/{proposal_id}", response_model=ChecklistResponse)
async def get_checklist(
    proposal_id: int,
    user: CurrentUser = Depends(require_permission("proposals:read")),
    db: AsyncSession = Depends(get_db),
):
    """Lista documentos do checklist da proposta com URL de leitura pré-assinada."""
    result = await db.execute(
        select(Document).where(
            Document.proposal_id == proposal_id,
            Document.tenant_id == user.tenant_id,
            Document.deleted_at.is_(None),
        ).order_by(Document.created_at)
    )
    docs = result.scalars().all()
    responses = [_to_response(d, include_read_url=True) for d in docs]
    validated = sum(1 for d in docs if d.status == "validated")
    pending = sum(1 for d in docs if d.status in ("pending", "uploaded", "processing"))
    rejected = sum(1 for d in docs if d.status == "rejected")
    return ChecklistResponse(
        proposal_id=proposal_id,
        documents=responses,
        total=len(docs),
        validated=validated,
        pending=pending,
        rejected=rejected,
        is_complete=(len(docs) > 0 and validated == len(docs)),
    )


@router.get("/{document_id}/ocr-status", response_model=OcrStatusResponse)
async def get_ocr_status(
    document_id: int,
    user: CurrentUser = Depends(require_permission("proposals:read")),
    db: AsyncSession = Depends(get_db),
):
    """Status do OCR (polling). CPF nunca em claro."""
    doc = await _get_doc_for_tenant(document_id, user.tenant_id, db)
    return OcrStatusResponse(
        document_id=doc.id,
        ocr_status=doc.ocr_status,
        ocr_data=doc.ocr_data,
        ocr_confidence=float(doc.ocr_confidence) if doc.ocr_confidence else None,
        status=doc.status,
        rejection_reason=doc.rejection_reason,
    )


@router.post("/{document_id}/validate", response_model=DocumentResponse)
async def validate_document_manually(
    document_id: int,
    body: DocumentValidateRequest,
    user: CurrentUser = Depends(require_permission("proposals:read")),
    db: AsyncSession = Depends(get_db),
):
    """Validação manual pelo corretor/gerente."""
    doc = await _get_doc_for_tenant(document_id, user.tenant_id, db)
    if doc.status == "pending":
        raise HTTPException(
            status_code=422,
            detail={"error": "document_not_uploaded_yet"},
        )
    doc.status = "validated"
    doc.validated_by = user.user_id
    doc.validated_at = datetime.now(timezone.utc)
    doc.rejection_reason = None
    doc.updated_by = user.user_id
    await db.commit()
    await db.refresh(doc)
    if doc.proposal_id:
        is_complete = await check_checklist_complete(doc.proposal_id, user.tenant_id, db)
        if is_complete:
            from app.workers.ocr_tasks import notify_broker_checklist_complete
            notify_broker_checklist_complete.delay(
                proposal_id=doc.proposal_id,
                tenant_id=user.tenant_id,
            )
    return _to_response(doc)


@router.post("/{document_id}/reject", response_model=DocumentResponse)
async def reject_document(
    document_id: int,
    body: DocumentRejectRequest,
    user: CurrentUser = Depends(require_permission("proposals:read")),
    db: AsyncSession = Depends(get_db),
):
    """Rejeita documento e gera novo upload_token para reenvio."""
    import uuid
    doc = await _get_doc_for_tenant(document_id, user.tenant_id, db)
    doc.status = "rejected"
    doc.rejection_reason = body.rejection_reason
    doc.rejected_by = user.user_id
    doc.upload_token = str(uuid.uuid4())
    doc.upload_token_expires_at = (
        datetime.now(timezone.utc) + timedelta(days=settings.UPLOAD_TOKEN_EXPIRY_DAYS)
    )
    doc.updated_by = user.user_id
    await db.commit()
    await db.refresh(doc)
    logger.info(
        "Document rejected manually: doc_id=%s, by=%s, reason=%.50s",
        document_id, user.user_id, body.rejection_reason,
    )
    return _to_response(doc)


@router.post("/{document_id}/send-link", response_model=SendLinkResponse)
async def send_upload_link(
    document_id: int,
    user: CurrentUser = Depends(require_permission("proposals:read")),
    db: AsyncSession = Depends(get_db),
):
    """Envia (ou reenvia) link de upload ao lead via WhatsApp."""
    from app.models.lead import Lead
    from app.workers.ocr_tasks import send_document_link_to_lead

    doc = await _get_doc_for_tenant(document_id, user.tenant_id, db)
    lead = await db.get(Lead, doc.lead_id)
    if not lead:
        raise HTTPException(status_code=404, detail={"error": "lead_not_found"})
    upload_url = f"{settings.APP_BASE_URL}/doc-upload/{doc.upload_token}"
    type_label = _type_label_pt(doc.type)
    send_document_link_to_lead.delay(
        lead_id=lead.id,
        tenant_id=user.tenant_id,
        document_type_label=type_label,
        upload_url=upload_url,
    )
    whatsapp_queued = bool(settings.ZAPI_INSTANCE_ID and settings.ZAPI_TOKEN)
    email_queued = bool(settings.SENDGRID_API_KEY)
    return SendLinkResponse(
        status="queued",
        upload_url=upload_url,
        manual_link=upload_url,  # sempre retornado (mesmo sem WhatsApp/email)
        whatsapp_queued=whatsapp_queued,
        email_queued=email_queued,
    )


# ---------- Públicos (sem JWT) ----------

@router.post("/upload-url", response_model=UploadUrlResponse)
async def get_upload_url(
    body: UploadUrlRequest,
    db: AsyncSession = Depends(get_db_public),
):
    """Público: valida token e retorna URL pré-assinada S3 para PUT. Rate limit 10/min."""
    await _check_rate_limit(body.upload_token, limit=10, window_seconds=60)
    doc, presigned_url = await get_presigned_upload_url(body.upload_token, db)
    return UploadUrlResponse(
        presigned_url=presigned_url,
        document_id=doc.id,
        document_type=doc.type,
        expires_in_seconds=settings.S3_PRESIGNED_EXPIRY_SECONDS,
    )


@router.post("/{document_id}/confirm", response_model=DocumentResponse)
async def confirm_document_upload(
    document_id: int,
    body: ConfirmUploadRequest,
    db: AsyncSession = Depends(get_db_public),
):
    """Público: confirma upload e dispara OCR."""
    # Pré-valida billing antes de confirmar upload/enfileirar OCR.
    # Isso evita criar estado "uploaded/pending" quando não há créditos ou a conta está bloqueada.
    doc_pre = await db.execute(
        select(Document).where(
            Document.id == document_id,
            Document.upload_token == body.upload_token,
            Document.deleted_at.is_(None),
        )
    )
    doc = doc_pre.scalar_one_or_none()
    if not doc:
        # Mantém o mesmo comportamento sem revelar detalhes.
        raise HTTPException(status_code=404, detail={"error": "document_not_found"})

    # Billing: subscription + feature
    sub_res = await db.execute(
        select(TenantSubscription).where(TenantSubscription.tenant_id == doc.tenant_id)
    )
    sub = sub_res.scalar_one_or_none()
    if not sub:
        raise HTTPException(status_code=402, detail={"error": "account_not_subscribed"})

    status_value = sub.status.value if hasattr(sub.status, "value") else sub.status

    if status_value == SubscriptionStatusEnum.grace_period.value:
        raise HTTPException(
            status_code=402,
            detail={
                "error": "account_read_only",
                "status": status_value,
                "grace_period_end": sub.grace_period_end,
            },
        )
    if status_value in (
        SubscriptionStatusEnum.suspended.value,
        SubscriptionStatusEnum.cancelled.value,
    ):
        raise HTTPException(
            status_code=402,
            detail={"error": "account_suspended", "status": status_value},
        )

    features_enabled = list(sub.plan.features_enabled) if sub.plan else []
    if "digital_closing" not in features_enabled:
        raise HTTPException(
            status_code=402,
            detail={
                "error": "feature_not_in_plan",
                "feature": "digital_closing",
                "current_plan": sub.plan.name if sub.plan else None,
                "upgrade_url": "https://app.nextgenimob.com.br/billing/upgrade",
            },
        )

    # Billing: debitar crédito OCR (1 por OCR)
    ok = await debit_credits(
        tenant_id=doc.tenant_id,
        credit_type=CreditTypeEnum.ocr,
        amount=1,
        reference_type="document",
        reference_id=doc.id,
        description="OCR",
        user_id=None,
        db=db,
    )
    if not ok:
        raise HTTPException(
            status_code=402,
            detail={"error": "insufficient_credits", "credit_type": "ocr"},
        )

    # Confirma upload (atualiza doc.status + file_hash/file_url) e só então dispara OCR.
    doc = await confirm_upload(
        document_id=document_id,
        upload_token=body.upload_token,
        file_name=body.file_name,
        file_size_kb=body.file_size_kb,
        mime_type=body.mime_type,
        db=db,
    )
    # Dispara OCR em background; SHA-256 é calculado no Celery (não neste endpoint).
    from app.workers.ocr_tasks import run_ocr

    run_ocr.delay(doc.id)
    return _to_response(doc, include_read_url=False)
