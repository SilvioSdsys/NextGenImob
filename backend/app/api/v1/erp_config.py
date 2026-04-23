"""Gestão de integrações ERP por tenant."""

from __future__ import annotations

import logging
from datetime import datetime, timezone

import httpx
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.rbac import CurrentUser, get_db, require_permission
from app.middleware.feature_access import require_write_access
from app.models.erp import TenantERPConfig
from app.schemas.erp import (
    ERPConfigCreate,
    ERPConfigMaskedResponse,
    ERPConfigUpdate,
    ERPSyncLogResponse,
    ERPTestWebhookResponse,
)
from app.services.erp_service import sign_payload

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/erp-configs", tags=["erp-config"])


def _mask_secret_val(v: str | None) -> str | None:
    if not v:
        return None
    return "***configurado***"


def _mask_api_key(v: str | None) -> str | None:
    if not v:
        return None
    if len(v) <= 4:
        return "****"
    return "***" + v[-4:]


def to_masked(c: TenantERPConfig) -> ERPConfigMaskedResponse:
    return ERPConfigMaskedResponse(
        id=c.id,
        tenant_id=c.tenant_id,
        erp_type=c.erp_type.value,
        name=c.name,
        webhook_url=c.webhook_url,
        api_base_url=c.api_base_url,
        is_active=c.is_active,
        sync_on_sale=c.sync_on_sale,
        sync_on_cancel=c.sync_on_cancel,
        erp_config=c.erp_config,
        api_key=_mask_api_key(c.api_key),
        webhook_secret=_mask_secret_val(c.webhook_secret),
        inbound_secret=_mask_secret_val(c.inbound_secret),
        created_at=c.created_at,
        updated_at=c.updated_at,
    )


@router.get("/", response_model=list[ERPConfigMaskedResponse])
async def list_erp_configs(
    user: CurrentUser = Depends(require_permission("billing:manage")),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(TenantERPConfig).where(
            TenantERPConfig.tenant_id == user.tenant_id,
            TenantERPConfig.deleted_at.is_(None),
        )
    )
    rows = result.scalars().all()
    return [to_masked(c) for c in rows]


@router.post("/", response_model=ERPConfigMaskedResponse)
async def create_erp_config(
    body: ERPConfigCreate,
    user: CurrentUser = Depends(require_permission("billing:manage")),
    db: AsyncSession = Depends(get_db),
    _: None = Depends(require_write_access()),
):
    config = TenantERPConfig(
        tenant_id=user.tenant_id,
        erp_type=body.erp_type,
        name=body.name,
        webhook_url=body.webhook_url,
        webhook_secret=body.webhook_secret,
        api_key=body.api_key,
        api_base_url=body.api_base_url,
        sync_on_sale=body.sync_on_sale,
        sync_on_cancel=body.sync_on_cancel,
        inbound_secret=body.inbound_secret,
        erp_config=body.erp_config,
    )
    db.add(config)
    await db.commit()
    await db.refresh(config)
    return to_masked(config)


@router.patch("/{config_id}", response_model=ERPConfigMaskedResponse)
async def update_erp_config(
    config_id: int,
    body: ERPConfigUpdate,
    user: CurrentUser = Depends(require_permission("billing:manage")),
    db: AsyncSession = Depends(get_db),
    _: None = Depends(require_write_access()),
):
    result = await db.execute(
        select(TenantERPConfig).where(
            TenantERPConfig.id == config_id,
            TenantERPConfig.tenant_id == user.tenant_id,
            TenantERPConfig.deleted_at.is_(None),
        )
    )
    config = result.scalar_one_or_none()
    if not config:
        raise HTTPException(status_code=404, detail="Configuração não encontrada")

    data = body.model_dump(exclude_unset=True)
    for field, value in data.items():
        setattr(config, field, value)

    await db.commit()
    await db.refresh(config)
    return to_masked(config)


@router.post("/{config_id}/test", response_model=ERPTestWebhookResponse)
async def test_erp_webhook(
    config_id: int,
    user: CurrentUser = Depends(require_permission("billing:manage")),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(TenantERPConfig).where(
            TenantERPConfig.id == config_id,
            TenantERPConfig.tenant_id == user.tenant_id,
            TenantERPConfig.deleted_at.is_(None),
        )
    )
    config = result.scalar_one_or_none()
    if not config:
        raise HTTPException(status_code=404, detail="Configuração não encontrada")

    if not config.webhook_url:
        return ERPTestWebhookResponse(success=False, error="webhook_url não configurado")

    test_payload = {
        "event": "test",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "message": "NextGen Imob — teste de integração ERP",
        "tenant_id": user.tenant_id,
    }
    headers = {"Content-Type": "application/json; charset=utf-8"}
    if config.webhook_secret:
        headers["X-NextGen-Signature"] = sign_payload(test_payload, config.webhook_secret)

    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.post(config.webhook_url, json=test_payload, headers=headers)
        ok = resp.status_code < 300
        return ERPTestWebhookResponse(success=ok, status_code=resp.status_code)
    except Exception as e:
        logger.warning("test_erp_webhook: %s", e)
        return ERPTestWebhookResponse(success=False, error=str(e)[:200])


@router.get("/{config_id}/logs", response_model=list[ERPSyncLogResponse])
async def get_erp_sync_logs(
    config_id: int,
    user: CurrentUser = Depends(require_permission("billing:manage")),
    db: AsyncSession = Depends(get_db),
    limit: int = Query(50, le=200),
):
    from app.models.erp import ERPSyncLog

    chk = await db.execute(
        select(TenantERPConfig.id).where(
            TenantERPConfig.id == config_id,
            TenantERPConfig.tenant_id == user.tenant_id,
            TenantERPConfig.deleted_at.is_(None),
        )
    )
    if chk.scalar_one_or_none() is None:
        raise HTTPException(status_code=404, detail="Configuração não encontrada")

    result = await db.execute(
        select(ERPSyncLog)
        .where(
            ERPSyncLog.erp_config_id == config_id,
            ERPSyncLog.tenant_id == user.tenant_id,
        )
        .order_by(ERPSyncLog.created_at.desc())
        .limit(limit)
    )
    rows = result.scalars().all()
    out: list[ERPSyncLogResponse] = []
    for r in rows:
        out.append(
            ERPSyncLogResponse(
                id=r.id,
                tenant_id=r.tenant_id,
                erp_config_id=r.erp_config_id,
                customer_id=r.customer_id,
                contract_id=r.contract_id,
                event_type=r.event_type,
                status=r.status.value,
                attempt_number=r.attempt_number,
                payload_sent=r.payload_sent,
                response_status=r.response_status,
                response_body=r.response_body,
                error_message=r.error_message,
                duration_ms=r.duration_ms,
                created_at=r.created_at,
            )
        )
    return out
