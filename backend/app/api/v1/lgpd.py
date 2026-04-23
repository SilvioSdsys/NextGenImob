"""API LGPD — relatório, anonimização, solicitações públicas e fila admin."""

# TODO: Vol. 6, Seção 3.4 — slowapi: POST /lgpd/requests ~5 req/min por IP (endpoint público).

from __future__ import annotations

import asyncio
import logging
from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db_public, sync_session_factory
from app.core.rbac import CurrentUser, get_db, require_permission
from app.models.lgpd import LGPDRequest
from app.schemas.lgpd import LGPDPublicRequestCreate, LGPDRequestOut, LGPDRequestUpdate
from app.services.lgpd_service import anonymize_lead_personal_data, generate_lgpd_report

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/lgpd", tags=["lgpd"])


@router.get("/leads/{lead_id}/report")
async def get_lgpd_report(
    lead_id: int,
    user: CurrentUser = Depends(require_permission("leads:read")),
    db: AsyncSession = Depends(get_db),
):
    """Relatório de dados do titular (PII de contato mascarado)."""

    def _run():
        with sync_session_factory() as sync_db:
            sync_db.info["tenant_id"] = user.tenant_id
            return generate_lgpd_report(lead_id, user.tenant_id, sync_db)

    try:
        return await asyncio.to_thread(_run)
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e)) from e


@router.delete("/leads/{lead_id}/personal-data")
async def delete_lead_personal_data(
    lead_id: int,
    user: CurrentUser = Depends(require_permission("leads:delete")),
    _: AsyncSession = Depends(get_db),
):
    """Anonimiza PII do lead. Bloqueado se houver Customer (contrato)."""

    def _run():
        with sync_session_factory() as sync_db:
            sync_db.info["tenant_id"] = user.tenant_id
            return anonymize_lead_personal_data(
                lead_id=lead_id,
                tenant_id=user.tenant_id,
                requested_by_user_id=user.user_id,
                db=sync_db,
            )

    try:
        return await asyncio.to_thread(_run)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e)) from e


@router.post("/requests", status_code=status.HTTP_201_CREATED)
async def submit_lgpd_request(
    body: LGPDPublicRequestCreate,
    db: AsyncSession = Depends(get_db_public),
):
    """Endpoint público: titular registra solicitação (sem JWT)."""
    req = LGPDRequest(
        tenant_id=body.tenant_id,
        request_type=body.request_type,
        requester_email=str(body.email),
        status="pending",
    )
    db.add(req)
    await db.commit()
    await db.refresh(req)
    logger.info(
        "[LGPD] Solicitação %s recebida (tenant=%s, protocolo=%s)",
        body.request_type,
        body.tenant_id,
        req.id,
    )
    return {
        "message": "Solicitação registrada. Resposta em até 15 dias úteis.",
        "protocol": req.id,
    }


@router.get("/requests", response_model=list[LGPDRequestOut])
async def list_lgpd_requests(
    user: CurrentUser = Depends(require_permission("billing:manage")),
    db: AsyncSession = Depends(get_db),
    status_filter: Optional[str] = Query(None, alias="status"),
):
    q = select(LGPDRequest).where(LGPDRequest.tenant_id == user.tenant_id)
    if status_filter:
        q = q.where(LGPDRequest.status == status_filter)
    q = q.order_by(LGPDRequest.created_at.desc())
    result = await db.execute(q)
    rows = result.scalars().all()
    return [LGPDRequestOut.model_validate(r) for r in rows]


@router.patch("/requests/{request_id}", response_model=LGPDRequestOut)
async def update_lgpd_request(
    request_id: int,
    body: LGPDRequestUpdate,
    user: CurrentUser = Depends(require_permission("billing:manage")),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(LGPDRequest).where(
            LGPDRequest.id == request_id,
            LGPDRequest.tenant_id == user.tenant_id,
        )
    )
    req = result.scalar_one_or_none()
    if not req:
        raise HTTPException(status_code=404, detail="Solicitação não encontrada")

    if body.status is not None:
        req.status = body.status
    if body.rejection_reason is not None:
        req.rejection_reason = body.rejection_reason
    req.processed_by = user.user_id
    if req.status == "completed":
        req.completed_at = datetime.now(timezone.utc)

    await db.commit()
    await db.refresh(req)
    return LGPDRequestOut.model_validate(req)
