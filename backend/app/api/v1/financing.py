"""API — esteira de financiamento (Caixa/CEF, modo mock)."""

# TODO: Vol. 6, Seção 3.4 — slowapi: POST /financing/doc-upload/{token} ~10 req/min por token.
# pip install slowapi

from __future__ import annotations

import asyncio
import os
from datetime import datetime, timedelta, timezone
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from app.core.database import get_db_public, sync_session_factory
from app.core.rbac import CurrentUser, get_db, require_permission
from app.models.contract import Customer
from app.models.financing import (
    FinancingDocument,
    FinancingProcess,
    FinancingStatusEnum,
    FinancingTimeline,
)
from app.models.lead import Lead
from app.schemas.financing import (
    FinancingDetailResponse,
    FinancingDocumentOut,
    FinancingProcessOut,
    FinancingTimelineOut,
    QueryFGTSRequest,
    StartFinancingRequest,
    UpdateStatusRequest,
    ValidateDocRequest,
)
from app.services.financing_service import (
    create_financing_process,
    generate_upload_links,
    query_fgts_balance,
    update_financing_status,
)

router = APIRouter(prefix="/financing", tags=["financing"])


def _process_out(p: FinancingProcess) -> FinancingProcessOut:
    return FinancingProcessOut(
        id=p.id,
        tenant_id=p.tenant_id,
        customer_id=p.customer_id,
        modality=p.modality.value if hasattr(p.modality, "value") else str(p.modality),
        status=p.status.value if hasattr(p.status, "value") else str(p.status),
        bank_name=p.bank_name,
        bank_process_id=p.bank_process_id,
        requested_value=p.requested_value,
        approved_value=p.approved_value,
        interest_rate=p.interest_rate,
        term_months=p.term_months,
        fgts_balance=p.fgts_balance,
        fgts_queried_at=p.fgts_queried_at,
        bank_notes=p.bank_notes,
        responsible_id=p.responsible_id,
        submitted_to_bank_at=p.submitted_to_bank_at,
        bank_approved_at=p.bank_approved_at,
        credit_released_at=p.credit_released_at,
        created_at=p.created_at,
        updated_at=p.updated_at,
    )


@router.post("/customers/{customer_id}/start", response_model=FinancingProcessOut)
async def start_financing(
    customer_id: int,
    body: StartFinancingRequest,
    user: CurrentUser = Depends(require_permission("customers:portal_manage")),
    db: AsyncSession = Depends(get_db),
):
    res = await db.execute(
        select(Customer).where(
            Customer.id == customer_id,
            Customer.deleted_at.is_(None),
        )
    )
    customer = res.scalar_one_or_none()
    if not customer:
        raise HTTPException(status_code=404, detail="Cliente não encontrado")
    if customer.tenant_id != user.tenant_id:
        raise HTTPException(status_code=403, detail="Cliente de outro tenant")

    def _work() -> FinancingProcess:
        with sync_session_factory() as sync_db:
            sync_db.info["tenant_id"] = user.tenant_id
            return create_financing_process(
                customer_id=customer_id,
                tenant_id=user.tenant_id,
                modality=body.modality,
                responsible_id=user.user_id,
                db=sync_db,
            )

    proc = await asyncio.to_thread(_work)
    res2 = await db.execute(
        select(FinancingProcess).where(
            FinancingProcess.id == proc.id,
            FinancingProcess.deleted_at.is_(None),
        )
    )
    fresh = res2.scalar_one_or_none()
    if not fresh:
        raise HTTPException(status_code=500, detail="Falha ao carregar processo")
    return _process_out(fresh)


@router.get("/customers/{customer_id}", response_model=FinancingDetailResponse)
async def get_financing_process(
    customer_id: int,
    user: CurrentUser = Depends(require_permission("customers:read")),
    db: AsyncSession = Depends(get_db),
):
    res = await db.execute(
        select(FinancingProcess).where(
            FinancingProcess.customer_id == customer_id,
            FinancingProcess.deleted_at.is_(None),
        )
    )
    process = res.scalar_one_or_none()
    if not process:
        raise HTTPException(status_code=404, detail="Processo não encontrado")

    docs_r = await db.execute(
        select(FinancingDocument)
        .where(
            FinancingDocument.process_id == process.id,
            FinancingDocument.deleted_at.is_(None),
        )
        .order_by(FinancingDocument.id)
    )
    docs = docs_r.scalars().all()

    tl_r = await db.execute(
        select(FinancingTimeline)
        .where(FinancingTimeline.process_id == process.id)
        .order_by(FinancingTimeline.created_at.desc())
    )
    timeline = tl_r.scalars().all()

    return FinancingDetailResponse(
        process=_process_out(process),
        documents=[
            FinancingDocumentOut(
                id=d.id,
                process_id=d.process_id,
                doc_type=d.doc_type.value,
                label=d.label,
                is_required=d.is_required,
                status=d.status,
                s3_key=d.s3_key,
                rejection_reason=d.rejection_reason,
                validated_at=d.validated_at,
                validated_by=d.validated_by,
                created_at=d.created_at,
            )
            for d in docs
        ],
        timeline=[
            FinancingTimelineOut(
                id=t.id,
                process_id=t.process_id,
                event_type=t.event_type,
                description=t.description,
                created_by=t.created_by,
                event_metadata=t.event_metadata,
                created_at=t.created_at,
            )
            for t in timeline
        ],
    )


@router.get("/portal/by-token/{portal_token}", response_model=FinancingDetailResponse)
async def get_financing_by_portal_token(
    portal_token: str,
    request: Request,
    db: AsyncSession = Depends(get_db_public),
):
    res = await db.execute(
        select(Customer).where(
            Customer.portal_access_token == portal_token,
            Customer.deleted_at.is_(None),
        )
    )
    customer = res.scalar_one_or_none()
    if not customer:
        raise HTTPException(status_code=404, detail="Link do portal inválido")

    res_p = await db.execute(
        select(FinancingProcess).where(
            FinancingProcess.customer_id == customer.id,
            FinancingProcess.deleted_at.is_(None),
        )
    )
    process = res_p.scalar_one_or_none()
    if not process:
        raise HTTPException(status_code=404, detail="Nenhum processo de financiamento")

    cid, tid, lid = customer.id, customer.tenant_id, customer.lead_id
    client_host = request.client.host if request.client else None
    user_agent_hdr = request.headers.get("user-agent")

    def _maybe_portal_consent() -> None:
        with sync_session_factory() as sync_db:
            from sqlalchemy import select as sa_select

            from app.models.lgpd import ConsentLog
            from app.services.lgpd_service import register_consent

            existing = sync_db.execute(
                sa_select(ConsentLog.id).where(
                    ConsentLog.customer_id == cid,
                    ConsentLog.consent_type == "portal_access",
                ).limit(1)
            ).scalar_one_or_none()
            if existing:
                return
            register_consent(
                tenant_id=tid,
                consent_type="portal_access",
                source="portal",
                db=sync_db,
                customer_id=cid,
                lead_id=lid,
                ip_address=client_host,
                user_agent=user_agent_hdr,
            )

    try:
        await asyncio.to_thread(_maybe_portal_consent)
    except Exception:
        pass  # não bloquear portal se consentimento falhar

    # Escopo manual por tenant (sessão pública sem JWT)
    docs_r = await db.execute(
        select(FinancingDocument).where(
            FinancingDocument.process_id == process.id,
            FinancingDocument.tenant_id == process.tenant_id,
            FinancingDocument.deleted_at.is_(None),
        )
    )
    docs = docs_r.scalars().all()
    tl_r = await db.execute(
        select(FinancingTimeline).where(
            FinancingTimeline.process_id == process.id,
            FinancingTimeline.tenant_id == process.tenant_id,
        ).order_by(FinancingTimeline.created_at.desc())
    )
    timeline = tl_r.scalars().all()

    def _portal_links() -> list[dict[str, Any]]:
        with sync_session_factory() as sync_db:
            sync_db.info["tenant_id"] = process.tenant_id
            return generate_upload_links(process.id, process.tenant_id, sync_db)

    upload_links = await asyncio.to_thread(_portal_links)

    return FinancingDetailResponse(
        process=_process_out(process),
        documents=[
            FinancingDocumentOut(
                id=d.id,
                process_id=d.process_id,
                doc_type=d.doc_type.value,
                label=d.label,
                is_required=d.is_required,
                status=d.status,
                s3_key=d.s3_key,
                rejection_reason=d.rejection_reason,
                validated_at=d.validated_at,
                validated_by=d.validated_by,
                created_at=d.created_at,
            )
            for d in docs
        ],
        timeline=[
            FinancingTimelineOut(
                id=t.id,
                process_id=t.process_id,
                event_type=t.event_type,
                description=t.description,
                created_by=t.created_by,
                event_metadata=t.event_metadata,
                created_at=t.created_at,
            )
            for t in timeline
        ],
        upload_links=upload_links,
    )


@router.patch("/{process_id}/status", response_model=FinancingProcessOut)
async def update_status(
    process_id: int,
    body: UpdateStatusRequest,
    user: CurrentUser = Depends(require_permission("customers:portal_manage")),
    db: AsyncSession = Depends(get_db),
):
    extra = body.model_dump(exclude={"status", "notes"}, exclude_none=True)

    def _work() -> FinancingProcess:
        with sync_session_factory() as sync_db:
            sync_db.info["tenant_id"] = user.tenant_id
            return update_financing_status(
                process_id=process_id,
                tenant_id=user.tenant_id,
                new_status=body.status,
                notes=body.notes,
                updated_by=user.user_id,
                db=sync_db,
                **extra,
            )

    try:
        await asyncio.to_thread(_work)
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e)) from e

    res = await db.execute(
        select(FinancingProcess).where(
            FinancingProcess.id == process_id,
            FinancingProcess.deleted_at.is_(None),
        )
    )
    fresh = res.scalar_one_or_none()
    if not fresh:
        raise HTTPException(status_code=404, detail="Processo não encontrado")
    return _process_out(fresh)


@router.post("/{process_id}/query-fgts")
async def query_fgts(
    process_id: int,
    body: QueryFGTSRequest,
    user: CurrentUser = Depends(require_permission("customers:portal_manage")),
    db: AsyncSession = Depends(get_db),
):
    res = await db.execute(
        select(FinancingProcess).where(
            FinancingProcess.id == process_id,
            FinancingProcess.deleted_at.is_(None),
        )
    )
    proc = res.scalar_one_or_none()
    if not proc:
        raise HTTPException(status_code=404, detail="Processo não encontrado")

    def _work() -> float:
        with sync_session_factory() as sync_db:
            sync_db.info["tenant_id"] = user.tenant_id
            bal = query_fgts_balance(body.cpf, process_id, user.tenant_id, sync_db)
            return float(bal)

    try:
        bal = await asyncio.to_thread(_work)
    except NotImplementedError as e:
        raise HTTPException(status_code=501, detail=str(e)) from e

    return {"fgts_balance": bal, "mock": not os.getenv("CAIXA_API_KEY")}


@router.get("/{process_id}/upload-links")
async def get_upload_links(
    process_id: int,
    user: CurrentUser = Depends(require_permission("customers:portal_manage")),
    db: AsyncSession = Depends(get_db),
):
    res = await db.execute(
        select(FinancingProcess).where(
            FinancingProcess.id == process_id,
            FinancingProcess.deleted_at.is_(None),
        )
    )
    if not res.scalar_one_or_none():
        raise HTTPException(status_code=404, detail="Processo não encontrado")

    def _work() -> list[dict[str, Any]]:
        with sync_session_factory() as sync_db:
            sync_db.info["tenant_id"] = user.tenant_id
            return generate_upload_links(process_id, user.tenant_id, sync_db)

    return await asyncio.to_thread(_work)


@router.patch("/documents/{doc_id}/validate", response_model=FinancingDocumentOut)
async def validate_document(
    doc_id: int,
    body: ValidateDocRequest,
    user: CurrentUser = Depends(require_permission("customers:portal_manage")),
    db: AsyncSession = Depends(get_db),
):
    if not body.approved and not (body.rejection_reason or "").strip():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Informe o motivo da rejeição",
        )

    result = await db.execute(
        select(FinancingDocument).where(FinancingDocument.id == doc_id)
    )
    doc = result.scalar_one_or_none()
    if not doc:
        raise HTTPException(status_code=404, detail="Documento não encontrado")

    proc_res = await db.execute(
        select(FinancingProcess).where(FinancingProcess.id == doc.process_id)
    )
    proc = proc_res.scalar_one_or_none()
    if not proc or proc.tenant_id != user.tenant_id:
        raise HTTPException(status_code=404, detail="Documento não encontrado")

    now = datetime.now(timezone.utc)
    if body.approved:
        doc.status = "validated"
        doc.validated_at = now
        doc.validated_by = user.user_id
        doc.rejection_reason = None
    else:
        doc.status = "rejected"
        doc.rejection_reason = body.rejection_reason

    await db.commit()
    await db.refresh(doc)

    if body.approved:
        from app.workers.financing_tasks import check_document_completeness

        check_document_completeness.delay(doc.process_id, user.tenant_id)

    return FinancingDocumentOut(
        id=doc.id,
        process_id=doc.process_id,
        doc_type=doc.doc_type.value,
        label=doc.label,
        is_required=doc.is_required,
        status=doc.status,
        s3_key=doc.s3_key,
        rejection_reason=doc.rejection_reason,
        validated_at=doc.validated_at,
        validated_by=doc.validated_by,
        created_at=doc.created_at,
    )


@router.post("/doc-upload/{upload_token}")
async def upload_document_by_token(
    upload_token: str,
    db: AsyncSession = Depends(get_db_public),
):
    now = datetime.now(timezone.utc)
    result = await db.execute(
        select(FinancingDocument).where(
            FinancingDocument.upload_token == upload_token,
            FinancingDocument.upload_token_expires_at.is_not(None),
            FinancingDocument.upload_token_expires_at > now,
            FinancingDocument.deleted_at.is_(None),
        )
    )
    doc = result.scalar_one_or_none()
    if not doc:
        raise HTTPException(status_code=404, detail="Link inválido ou expirado")

    doc.status = "uploaded"
    await db.commit()
    return {"message": "Documento recebido. Aguardando validação do gestor."}


@router.get("/summary")
async def get_financing_summary(
    user: CurrentUser = Depends(require_permission("analytics:read")),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(FinancingProcess.status, func.count().label("cnt")).where(
            FinancingProcess.tenant_id == user.tenant_id,
            FinancingProcess.deleted_at.is_(None),
        ).group_by(FinancingProcess.status)
    )
    distribution: dict[str, int] = {}
    for row in result:
        key = row.status.value if hasattr(row.status, "value") else str(row.status)
        distribution[key] = int(row.cnt)

    total = sum(distribution.values())
    approved = distribution.get("aprovado", 0) + distribution.get("aprovado_parcial", 0)
    released = distribution.get("liberado", 0)

    return {
        "total": total,
        "by_status": distribution,
        "approval_rate": round(approved / total * 100, 1) if total > 0 else 0.0,
        "release_rate": round(released / total * 100, 1) if total > 0 else 0.0,
        "pending_docs": distribution.get("documentacao", 0),
        "under_analysis": distribution.get("analise_banco", 0),
    }


@router.get("/attention-queue")
async def financing_attention_queue(
    user: CurrentUser = Depends(require_permission("analytics:read")),
    db: AsyncSession = Depends(get_db),
):
    """Processos em complementacao ou analise_banco há mais de 7 dias (por updated_at)."""
    cutoff = datetime.now(timezone.utc) - timedelta(days=7)
    statuses = (FinancingStatusEnum.complementacao, FinancingStatusEnum.analise_banco)

    res = await db.execute(
        select(FinancingProcess, Lead.name)
        .join(Customer, Customer.id == FinancingProcess.customer_id)
        .join(Lead, Lead.id == Customer.lead_id)
        .where(
            FinancingProcess.tenant_id == user.tenant_id,
            FinancingProcess.deleted_at.is_(None),
            FinancingProcess.status.in_(statuses),
            FinancingProcess.updated_at < cutoff,
        )
    )
    rows = res.all()
    return [
        {
            "process_id": p.id,
            "customer_id": p.customer_id,
            "lead_name": name,
            "status": p.status.value,
            "updated_at": p.updated_at.isoformat() if p.updated_at else None,
        }
        for p, name in rows
    ]
