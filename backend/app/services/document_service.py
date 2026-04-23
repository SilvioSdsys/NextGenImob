"""
Serviço de documentos: checklist, upload_token, presigned S3, confirm, checklist complete.
file_url e s3_key NUNCA retornados nos endpoints; leitura sempre via pre-signed URL.
"""
import logging
import uuid
from datetime import datetime, timedelta, timezone
from typing import Optional

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.models.document import Document
from app.services.storage_service import (
    generate_presigned_get_url,
    generate_presigned_put_url,
    head_object as storage_head,
)

logger = logging.getLogger(__name__)

def _presigned_put(s3_key: str) -> str:
    return generate_presigned_put_url(s3_key, settings.S3_PRESIGNED_EXPIRY_SECONDS)


ALLOWED_MIME_TYPES = {
    "image/jpeg",
    "image/jpg",
    "image/png",
    "image/webp",
    "application/pdf",
}
MAX_FILE_SIZE_KB = 10 * 1024  # 10 MB


async def create_document_for_checklist(
    lead_id: int,
    proposal_id: Optional[int],
    doc_type: str,
    tenant_id: int,
    created_by: int,
    db: AsyncSession,
) -> Document:
    """Cria documento vazio no checklist com upload_token gerado."""
    token = str(uuid.uuid4())
    expires_at = datetime.now(timezone.utc) + timedelta(
        days=settings.UPLOAD_TOKEN_EXPIRY_DAYS
    )

    doc = Document(
        tenant_id=tenant_id,
        lead_id=lead_id,
        proposal_id=proposal_id,
        type=doc_type,
        status="pending",
        upload_token=token,
        upload_token_expires_at=expires_at,
        created_by=created_by,
    )
    db.add(doc)
    await db.commit()
    await db.refresh(doc)
    logger.info(
        "Document created: id=%s, type=%s, lead=%s, proposal=%s, tenant=%s",
        doc.id, doc_type, lead_id, proposal_id, tenant_id,
    )
    return doc


async def get_presigned_upload_url(
    upload_token: str,
    db: AsyncSession,
) -> tuple[Document, str]:
    """
    Valida upload_token e retorna (document, presigned_put_url).
    404 token não encontrado, 410 expirado, 422 já validado.
    """
    result = await db.execute(
        select(Document).where(
            Document.upload_token == upload_token,
            Document.deleted_at.is_(None),
        )
    )
    doc = result.scalar_one_or_none()

    if not doc:
        raise HTTPException(status_code=404, detail={"error": "token_not_found"})

    now = datetime.now(timezone.utc)
    if doc.upload_token_expires_at and doc.upload_token_expires_at < now:
        raise HTTPException(status_code=410, detail={"error": "token_expired"})

    if doc.status == "validated":
        raise HTTPException(
            status_code=422,
            detail={"error": "document_already_validated", "status": doc.status},
        )

    s3_key = f"documents/{doc.tenant_id}/{doc.lead_id}/{doc.id}/{uuid.uuid4()}"
    presigned_url = _presigned_put(s3_key)

    doc.s3_key = s3_key
    await db.commit()
    await db.refresh(doc)
    return doc, presigned_url


async def confirm_upload(
    document_id: int,
    upload_token: str,
    file_name: str,
    file_size_kb: int,
    mime_type: str,
    db: AsyncSession,
) -> Document:
    """
    Confirma upload: valida token, HEAD no S3, SHA-256, atualiza doc, dispara OCR.
    """
    result = await db.execute(
        select(Document).where(
            Document.id == document_id,
            Document.upload_token == upload_token,
            Document.deleted_at.is_(None),
        )
    )
    doc = result.scalar_one_or_none()
    if not doc:
        raise HTTPException(status_code=404, detail={"error": "document_not_found"})

    if mime_type not in ALLOWED_MIME_TYPES:
        raise HTTPException(
            status_code=422,
            detail={"error": "invalid_mime_type", "allowed": list(ALLOWED_MIME_TYPES)},
        )

    if file_size_kb > MAX_FILE_SIZE_KB:
        raise HTTPException(
            status_code=422,
            detail={
                "error": "file_too_large",
                "max_kb": MAX_FILE_SIZE_KB,
                "received_kb": file_size_kb,
            },
        )

    if not doc.s3_key:
        raise HTTPException(
            status_code=422,
            detail={"error": "document_missing_s3_key"},
        )

    # HEAD no S3 (síncrono). Usar executor para não bloquear o event loop.
    import asyncio
    loop = asyncio.get_running_loop()

    exists = await loop.run_in_executor(None, storage_head, doc.s3_key)
    if not exists:
        raise HTTPException(
            status_code=422,
            detail={"error": "file_not_found_in_s3"},
        )

    doc.status = "uploaded"
    doc.file_name = file_name
    doc.file_size_kb = file_size_kb
    doc.mime_type = mime_type
    doc.file_hash = None  # SHA-256 calculado no Celery (run_ocr)
    doc.file_url = f"s3://{settings.AWS_S3_BUCKET}/{doc.s3_key}"
    doc.uploaded_by_lead = True
    doc.ocr_status = "pending"
    doc.updated_at = datetime.now(timezone.utc)

    await db.commit()
    await db.refresh(doc)

    logger.info(
        "Upload confirmed: doc_id=%s, size=%sKB, mime=%s",
        doc.id, file_size_kb, mime_type,
    )
    return doc


def generate_read_presigned_url(s3_key: str) -> str:
    """URL pré-assinada de leitura (GET), expiração 1h."""
    return generate_presigned_get_url(s3_key, settings.S3_READ_PRESIGNED_EXPIRY_SECONDS)


async def check_checklist_complete(
    proposal_id: int,
    tenant_id: int,
    db: AsyncSession,
) -> bool:
    """True se todos os documentos da proposta estão validated."""
    result = await db.execute(
        select(Document).where(
            Document.proposal_id == proposal_id,
            Document.tenant_id == tenant_id,
            Document.deleted_at.is_(None),
        )
    )
    docs = result.scalars().all()
    if not docs:
        return False
    return all(d.status == "validated" for d in docs)
