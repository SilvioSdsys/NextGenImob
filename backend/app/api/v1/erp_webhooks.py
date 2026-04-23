"""
Webhook de entrada: ERP → NextGen (público, validação HMAC opcional).
"""

from __future__ import annotations

import hashlib
import hmac
import json
import logging

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db_public

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/erp", tags=["erp-webhooks"])


@router.post("/webhook/{tenant_id}/{erp_config_id}")
async def receive_erp_webhook(
    tenant_id: int,
    erp_config_id: int,
    request: Request,
    db: AsyncSession = Depends(get_db_public),
):
    from app.models.erp import TenantERPConfig

    payload_bytes = await request.body()

    result = await db.execute(
        select(TenantERPConfig).where(
            TenantERPConfig.id == erp_config_id,
            TenantERPConfig.tenant_id == tenant_id,
            TenantERPConfig.is_active.is_(True),
            TenantERPConfig.deleted_at.is_(None),
        )
    )
    erp_config = result.scalar_one_or_none()
    if not erp_config:
        raise HTTPException(status_code=404, detail="ERP config not found")

    if erp_config.inbound_secret:
        sig_header = request.headers.get("X-ERP-Signature", "")
        expected = "sha256=" + hmac.new(
            erp_config.inbound_secret.encode("utf-8"),
            payload_bytes,
            hashlib.sha256,
        ).hexdigest()
        if not hmac.compare_digest(sig_header, expected):
            raise HTTPException(status_code=401, detail="Invalid signature")

    try:
        event = json.loads(payload_bytes.decode("utf-8") or "{}")
    except json.JSONDecodeError:
        raise HTTPException(status_code=400, detail="Invalid JSON")

    event_type = event.get("event") or event.get("tipo_evento")

    if event_type == "payment_received":
        await _handle_payment_received(event, tenant_id, db)
    elif event_type == "payment_overdue":
        await _handle_payment_overdue(event, tenant_id, db)
    elif event_type == "construction_update":
        await _handle_construction_update(event, tenant_id, db)
    else:
        logger.info("[ERP Webhook] Evento desconhecido ignorado: %s", event_type)

    return {"received": True}


async def _handle_payment_received(event: dict, tenant_id: int, db: AsyncSession) -> None:
    logger.info("[ERP] Pagamento recebido tenant=%s event=%s", tenant_id, event)


async def _handle_payment_overdue(event: dict, tenant_id: int, db: AsyncSession) -> None:
    logger.warning("[ERP] Parcela em atraso tenant=%s event=%s", tenant_id, event)


async def _handle_construction_update(event: dict, tenant_id: int, db: AsyncSession) -> None:
    logger.info("[ERP] Atualização de obra tenant=%s event=%s", tenant_id, event)
