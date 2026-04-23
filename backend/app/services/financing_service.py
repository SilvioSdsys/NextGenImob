"""
Esteira de financiamento — modo mock sem CAIXA_API_KEY.

Interface pública estável para troca futura por APIs reais.
"""

from __future__ import annotations

import logging
import os
import uuid
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from typing import Any, Optional

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.financing import (
    FinancingDocument,
    FinancingDocTypeEnum,
    FinancingModalityEnum,
    FinancingProcess,
    FinancingStatusEnum,
    FinancingTimeline,
)

logger = logging.getLogger(__name__)

REQUIRED_DOCS: dict[str, list[dict[str, str]]] = {
    "fgts_poupanca": [
        {"doc_type": "rg", "label": "RG ou CNH (frente e verso)"},
        {"doc_type": "cpf", "label": "CPF"},
        {"doc_type": "comprovante_renda", "label": "Holerite dos últimos 3 meses"},
        {"doc_type": "imposto_renda", "label": "Declaração IR (últimos 2 anos)"},
        {"doc_type": "extrato_fgts", "label": "Extrato FGTS (últimos 3 meses)"},
        {"doc_type": "extrato_bancario", "label": "Extrato bancário (últimos 3 meses)"},
        {"doc_type": "comprovante_estado_civil", "label": "Certidão de casamento ou nascimento"},
    ],
    "fgts_direto": [
        {"doc_type": "rg", "label": "RG ou CNH (frente e verso)"},
        {"doc_type": "cpf", "label": "CPF"},
        {"doc_type": "comprovante_renda", "label": "Holerite dos últimos 3 meses"},
        {"doc_type": "extrato_fgts", "label": "Extrato FGTS completo"},
        {"doc_type": "extrato_bancario", "label": "Extrato bancário (últimos 3 meses)"},
    ],
    "carta_credito": [
        {"doc_type": "rg", "label": "RG ou CNH (frente e verso)"},
        {"doc_type": "cpf", "label": "CPF"},
        {"doc_type": "comprovante_renda", "label": "Comprovante de renda"},
        {"doc_type": "imposto_renda", "label": "Declaração IR"},
        {"doc_type": "extrato_bancario", "label": "Extrato bancário (6 meses)"},
    ],
}


def _add_timeline_event(
    db: Session,
    process: FinancingProcess,
    event_type: str,
    description: str,
    created_by: Optional[int] = None,
    event_metadata: Optional[dict[str, Any]] = None,
) -> None:
    ev = FinancingTimeline(
        tenant_id=process.tenant_id,
        process_id=process.id,
        event_type=event_type,
        description=description,
        created_by=created_by if created_by else None,
        event_metadata=event_metadata,
    )
    db.add(ev)


def create_financing_process(
    customer_id: int,
    tenant_id: int,
    modality: str,
    responsible_id: Optional[int],
    db: Session,
) -> FinancingProcess:
    existing = db.execute(
        select(FinancingProcess).where(
            FinancingProcess.customer_id == customer_id,
            FinancingProcess.deleted_at.is_(None),
        )
    ).scalar_one_or_none()

    if existing:
        return existing

    try:
        mod_enum = FinancingModalityEnum(modality)
    except ValueError:
        mod_enum = FinancingModalityEnum.fgts_poupanca

    process = FinancingProcess(
        tenant_id=tenant_id,
        customer_id=customer_id,
        modality=mod_enum,
        status=FinancingStatusEnum.documentacao,
        bank_name="Caixa Econômica Federal",
        responsible_id=responsible_id,
    )
    db.add(process)
    db.flush()

    doc_templates = REQUIRED_DOCS.get(modality, REQUIRED_DOCS["fgts_poupanca"])
    for doc_template in doc_templates:
        token = uuid.uuid4().hex
        doc = FinancingDocument(
            tenant_id=tenant_id,
            process_id=process.id,
            doc_type=FinancingDocTypeEnum(doc_template["doc_type"]),
            label=doc_template["label"],
            is_required=True,
            status="pending",
            upload_token=token,
            upload_token_expires_at=datetime.now(timezone.utc) + timedelta(days=30),
        )
        db.add(doc)

    _add_timeline_event(
        db,
        process,
        "process_created",
        f"Processo de financiamento iniciado — modalidade: {modality}",
        responsible_id,
    )

    db.commit()
    db.refresh(process)
    return process


def query_fgts_balance(cpf: str, process_id: int, tenant_id: int, db: Session) -> Decimal:
    mock_mode = not os.getenv("CAIXA_API_KEY")

    if mock_mode:
        cpf_digits = "".join(c for c in cpf if c.isdigit())
        if len(cpf_digits) >= 4:
            last4 = int(cpf_digits[-4:])
            balance = Decimal(last4) * Decimal(100)
        else:
            balance = Decimal("15000.00")
        logger.info("[FGTS MOCK] saldo simulado R$ %s", balance)
    else:
        raise NotImplementedError(
            "Integração FGTS Digital não implementada. Configure CAIXA_API_KEY ou use modo mock."
        )

    process = db.get(FinancingProcess, process_id)
    if process and process.tenant_id == tenant_id:
        process.fgts_balance = balance
        process.fgts_queried_at = datetime.now(timezone.utc)
        _add_timeline_event(
            db,
            process,
            "fgts_queried",
            f"Saldo FGTS consultado: R$ {balance:,.2f}",
        )
        db.commit()

    return balance


def update_financing_status(
    process_id: int,
    tenant_id: int,
    new_status: str,
    notes: Optional[str],
    updated_by: Optional[int],
    db: Session,
    **kwargs: Any,
) -> FinancingProcess:
    process = db.get(FinancingProcess, process_id)
    if not process or process.tenant_id != tenant_id or process.deleted_at is not None:
        raise ValueError(f"Processo {process_id} não encontrado")

    old_status = process.status
    process.status = FinancingStatusEnum(new_status)

    if notes:
        process.bank_notes = notes

    for field in ("approved_value", "interest_rate", "term_months", "bank_process_id", "bank_name"):
        if field in kwargs and kwargs[field] is not None:
            val = kwargs[field]
            if field in ("approved_value", "interest_rate") and val is not None:
                val = Decimal(str(val))
            setattr(process, field, val)

    now = datetime.now(timezone.utc)
    if new_status == "analise_banco" and not process.submitted_to_bank_at:
        process.submitted_to_bank_at = now
    elif new_status in ("aprovado", "aprovado_parcial") and not process.bank_approved_at:
        process.bank_approved_at = now
    elif new_status == "liberado" and not process.credit_released_at:
        process.credit_released_at = now

    status_labels = {
        "documentacao": "Em coleta de documentos",
        "analise_banco": "Enviado para análise do banco",
        "complementacao": "Banco solicitou documentação adicional",
        "aprovado": "Aprovado pelo banco ✓",
        "aprovado_parcial": "Aprovado parcialmente pelo banco",
        "reprovado": "Reprovado pelo banco",
        "contrato_banco": "Aguardando assinatura do contrato bancário",
        "liberado": "Crédito liberado! 🎉",
        "cancelado": "Processo cancelado",
        "nao_iniciado": "Não iniciado",
    }
    description = status_labels.get(new_status, new_status)
    if notes:
        description += f" — {notes}"

    _add_timeline_event(
        db,
        process,
        f"status_changed_{new_status}",
        description,
        updated_by if updated_by else None,
        event_metadata={"old_status": old_status.value, "new_status": new_status},
    )

    db.commit()
    db.refresh(process)

    from app.workers.financing_tasks import notify_financing_status_change

    notify_financing_status_change.delay(process_id, new_status, tenant_id)

    return process


def generate_upload_links(process_id: int, tenant_id: int, db: Session) -> list[dict[str, Any]]:
    docs = db.execute(
        select(FinancingDocument).where(
            FinancingDocument.process_id == process_id,
            FinancingDocument.tenant_id == tenant_id,
            FinancingDocument.deleted_at.is_(None),
            FinancingDocument.status.in_(("pending", "rejected")),
        )
    ).scalars().all()

    base_url = os.getenv("APP_URL", "http://localhost:5173").rstrip("/")
    result: list[dict[str, Any]] = []
    now = datetime.now(timezone.utc)

    for doc in docs:
        if not doc.upload_token or (doc.upload_token_expires_at and doc.upload_token_expires_at < now):
            doc.upload_token = uuid.uuid4().hex
            doc.upload_token_expires_at = now + timedelta(days=30)

        dt = doc.doc_type.value if hasattr(doc.doc_type, "value") else str(doc.doc_type)
        result.append(
            {
                "doc_id": doc.id,
                "doc_type": dt,
                "label": doc.label,
                "status": doc.status,
                "upload_url": f"{base_url}/financiamento/doc-upload/{doc.upload_token}",
                "rejection_reason": doc.rejection_reason,
            }
        )

    db.commit()
    return result
