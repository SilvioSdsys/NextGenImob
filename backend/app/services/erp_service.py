"""
Integração ERP — Sienge, Omie, SAP, webhook genérico.

Modo mock: sem webhook_url → log de sucesso e retorno True.
HMAC SHA-256 no header X-NextGen-Signature quando webhook_secret existe.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import logging
import time
from datetime import datetime, timezone
from decimal import Decimal
from typing import Any, Optional

import httpx
from sqlalchemy.orm import Session

from app.models.contract import Contract, Customer
from app.models.erp import ERPSyncLog, ERPSyncStatusEnum, ERPTypeEnum, TenantERPConfig
from app.models.lead import Lead
from app.models.proposal import Proposal
from app.models.unit import Unit

logger = logging.getLogger(__name__)

RETRY_DELAYS = [60, 300, 1800]
REQUEST_TIMEOUT = 15.0


def _float_dec(v: Any) -> Optional[float]:
    if v is None:
        return None
    if isinstance(v, Decimal):
        return float(v)
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def build_sale_payload(
    customer: Customer,
    contract: Optional[Contract],
    lead: Optional[Lead],
    unit: Optional[Unit],
    proposal: Optional[Proposal],
    erp_type: ERPTypeEnum,
    erp_config: Optional[dict[str, Any]] = None,
) -> dict[str, Any]:
    lead_name = lead.name if lead else "—"
    base: dict[str, Any] = {
        "event": "sale_finalized",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "customer": {
            "id": customer.id,
            "name": lead_name,
            "cpf": None,
            "email": None,
            "phone": None,
        },
        "contract": {
            "id": contract.id if contract else None,
            "fully_signed_at": contract.fully_signed_at.isoformat()
            if contract and contract.fully_signed_at
            else None,
            "total_value": _float_dec(proposal.total_value) if proposal else None,
        },
        "unit": {
            "id": unit.id if unit else None,
            "number": unit.unit_number if unit else None,
            "block": unit.block if unit else None,
            "floor": unit.floor if unit else None,
            "area_sqm": _float_dec(unit.area_m2) if unit else None,
            "current_price": _float_dec(unit.current_price) if unit else None,
        },
        "financial_flow": {
            "entry_value": _float_dec(proposal.entry_value) if proposal else None,
            "monthly_installments": proposal.monthly_installments if proposal else None,
            "monthly_value": _float_dec(proposal.monthly_value) if proposal else None,
            "keys_value": _float_dec(proposal.keys_value) if proposal else None,
        },
    }

    cfg = erp_config or {}
    if erp_type == ERPTypeEnum.sienge:
        base["sienge"] = {
            "empresa_id": cfg.get("empresa_id"),
            "empreendimento_id": cfg.get("empreendimento_id"),
            "tipo_venda": "DIRETO",
        }
    elif erp_type == ERPTypeEnum.omie:
        base["omie"] = {
            "codigo_cliente": cfg.get("codigo_cliente"),
            "codigo_projeto": cfg.get("codigo_projeto"),
            "categoria": cfg.get("categoria", "1.01.01"),
        }

    return base


def sign_payload(payload: dict[str, Any], secret: str) -> str:
    body = json.dumps(payload, separators=(",", ":"), sort_keys=True).encode("utf-8")
    return "sha256=" + hmac.new(secret.encode("utf-8"), body, hashlib.sha256).hexdigest()


def _log_sync(
    db: Session,
    erp_config: TenantERPConfig,
    customer_id: Optional[int],
    contract_id: Optional[int],
    event_type: str,
    status: ERPSyncStatusEnum,
    attempt: int,
    payload: Optional[dict[str, Any]],
    response_status: Optional[int],
    response_body: Optional[str],
    error_message: Optional[str],
    duration_ms: int,
) -> None:
    log = ERPSyncLog(
        tenant_id=erp_config.tenant_id,
        erp_config_id=erp_config.id,
        customer_id=customer_id,
        contract_id=contract_id,
        event_type=event_type,
        status=status,
        attempt_number=attempt,
        payload_sent=payload,
        response_status=response_status,
        response_body=response_body,
        error_message=error_message,
        duration_ms=duration_ms or None,
    )
    db.add(log)
    db.commit()


def send_erp_webhook_sync(
    erp_config: TenantERPConfig,
    payload: dict[str, Any],
    customer_id: Optional[int],
    contract_id: Optional[int],
    db: Session,
    attempt: int = 1,
) -> bool:
    """
    Envia POST JSON ao ERP; registra ERPSyncLog.
    Sem webhook_url: mock sucesso (log success).
    """
    erp_label = erp_config.erp_type.value if hasattr(erp_config.erp_type, "value") else str(erp_config.erp_type)

    if not erp_config.webhook_url:
        logger.info(
            "[ERP MOCK] tenant=%s type=%s — webhook_url não configurado, simulando sucesso",
            erp_config.tenant_id,
            erp_label,
        )
        _log_sync(
            db,
            erp_config,
            customer_id,
            contract_id,
            payload.get("event") or "sale_finalized",
            ERPSyncStatusEnum.success,
            attempt,
            payload,
            200,
            '{"mock": true}',
            None,
            0,
        )
        return True

    headers = {"Content-Type": "application/json; charset=utf-8"}
    if erp_config.webhook_secret:
        headers["X-NextGen-Signature"] = sign_payload(payload, erp_config.webhook_secret)
    if erp_config.api_key:
        headers["Authorization"] = f"Bearer {erp_config.api_key}"

    body = json.dumps(payload, default=str)
    start = time.monotonic()

    try:
        with httpx.Client(timeout=REQUEST_TIMEOUT) as client:
            response = client.post(erp_config.webhook_url, content=body.encode("utf-8"), headers=headers)

        duration_ms = int((time.monotonic() - start) * 1000)
        success = response.status_code < 300
        status = ERPSyncStatusEnum.success if success else ERPSyncStatusEnum.failed
        text = (response.text or "")[:2000]

        _log_sync(
            db,
            erp_config,
            customer_id,
            contract_id,
            payload.get("event") or "sale_finalized",
            status,
            attempt,
            payload,
            response.status_code,
            text,
            None,
            duration_ms,
        )

        if success:
            logger.info(
                "[ERP] Webhook enviado tenant=%s erp=%s status=%s duration_ms=%s",
                erp_config.tenant_id,
                erp_label,
                response.status_code,
                duration_ms,
            )
        else:
            logger.warning(
                "[ERP] Webhook falhou tenant=%s erp=%s status=%s body=%s",
                erp_config.tenant_id,
                erp_label,
                response.status_code,
                response.text[:200] if response.text else "",
            )
        return success

    except Exception as e:
        duration_ms = int((time.monotonic() - start) * 1000)
        logger.error("[ERP] Exceção ao enviar webhook: %s", e)
        _log_sync(
            db,
            erp_config,
            customer_id,
            contract_id,
            payload.get("event") or "sale_finalized",
            ERPSyncStatusEnum.failed,
            attempt,
            payload,
            None,
            None,
            str(e)[:500],
            duration_ms,
        )
        return False
