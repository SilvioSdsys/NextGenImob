"""
Conformidade LGPD — Lei 13.709/2018.

Acesso, exclusão (anonimização), registro de consentimento e retenção documentada.
"""
from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Any, Optional

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.core.encryption import decrypt_value
from app.models.audit import AuditLog
from app.models.contract import Customer
from app.models.lgpd import ConsentLog
from app.models.lead import Lead
from app.models.lead_interaction import LeadInteraction

logger = logging.getLogger(__name__)

CURRENT_POLICY_VERSION = "v1.0"
CURRENT_POLICY_TEXT = (
    "O NextGen Imob coleta seus dados pessoais (nome, email, telefone) com base legal na "
    "execução de contrato (interesse em compra de imóvel) conforme Art. 7º, V da LGPD. "
    "Seus dados são utilizados exclusivamente para contato comercial sobre o imóvel de "
    "seu interesse. Você pode solicitar acesso, correção ou exclusão dos seus dados a "
    "qualquer momento pelo email privacidade@nextgenimob.com.br."
)

ANONYMIZED = "[DADO REMOVIDO — LGPD]"


def register_consent(
    tenant_id: int,
    consent_type: str,
    source: str,
    db: Session,
    lead_id: Optional[int] = None,
    customer_id: Optional[int] = None,
    ip_address: Optional[str] = None,
    user_agent: Optional[str] = None,
) -> ConsentLog:
    log = ConsentLog(
        tenant_id=tenant_id,
        lead_id=lead_id,
        customer_id=customer_id,
        consent_type=consent_type,
        consent_text=CURRENT_POLICY_TEXT,
        policy_version=CURRENT_POLICY_VERSION,
        ip_address=ip_address,
        user_agent=user_agent,
        source=source,
    )
    db.add(log)
    db.commit()
    db.refresh(log)
    return log


def generate_lgpd_report(lead_id: int, tenant_id: int, db: Session) -> dict[str, Any]:
    lead = db.execute(
        select(Lead).where(Lead.id == lead_id, Lead.tenant_id == tenant_id, Lead.deleted_at.is_(None))
    ).scalar_one_or_none()
    if not lead:
        raise ValueError(f"Lead {lead_id} não encontrado")

    email_plain = decrypt_value(lead.email_encrypted)
    phone_plain = decrypt_value(lead.phone_encrypted)

    interactions = db.execute(
        select(LeadInteraction)
        .where(LeadInteraction.lead_id == lead_id, LeadInteraction.tenant_id == tenant_id)
        .order_by(LeadInteraction.created_at)
    ).scalars().all()

    consents = db.execute(
        select(ConsentLog).where(
            ConsentLog.lead_id == lead_id,
            ConsentLog.tenant_id == tenant_id,
        )
    ).scalars().all()

    audits = db.execute(
        select(AuditLog).where(
            AuditLog.lead_id == lead_id,
            AuditLog.tenant_id == tenant_id,
        ).order_by(AuditLog.created_at)
    ).scalars().all()

    stage_val = lead.stage.value if hasattr(lead.stage, "value") else str(lead.stage)
    source_val = lead.source.value if hasattr(lead.source, "value") else str(lead.source)

    return {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "policy_version": CURRENT_POLICY_VERSION,
        "titular": {
            "nome": lead.name,
            "email_mascarado": _mask_email(email_plain) if email_plain else None,
            "telefone_mascarado": _mask_phone(phone_plain) if phone_plain else None,
            "origem": source_val,
            "criado_em": lead.created_at.isoformat() if lead.created_at else None,
            "stage_atual": stage_val,
            "tags": list(lead.tags or []),
        },
        "interacoes": [
            {
                "tipo": i.channel.value if hasattr(i.channel, "value") else str(i.channel),
                "data": i.created_at.isoformat() if i.created_at else None,
                "tem_transcricao": bool(i.transcription_text),
            }
            for i in interactions
        ],
        "consentimentos": [
            {
                "tipo": c.consent_type,
                "versao_politica": c.policy_version,
                "data": c.created_at.isoformat() if c.created_at else None,
                "fonte": c.source,
                "revogado_em": c.revoked_at.isoformat() if c.revoked_at else None,
            }
            for c in consents
        ],
        "acoes_auditadas": [
            {
                "acao": a.action,
                "data": a.created_at.isoformat() if a.created_at else None,
                "resultado": a.result,
            }
            for a in audits
        ],
        "base_legal": "Execução de contrato — Art. 7º, V da LGPD",
        "prazo_retencao": "2 anos (leads não convertidos) | 10 anos (contratos assinados)",
        "contato_dpo": "privacidade@nextgenimob.com.br",
    }


def anonymize_lead_personal_data(
    lead_id: int,
    tenant_id: int,
    requested_by_user_id: int,
    db: Session,
) -> dict[str, Any]:
    lead = db.execute(
        select(Lead).where(Lead.id == lead_id, Lead.tenant_id == tenant_id, Lead.deleted_at.is_(None))
    ).scalar_one_or_none()
    if not lead:
        raise ValueError(f"Lead {lead_id} não encontrado")

    customer = db.execute(
        select(Customer).where(
            Customer.lead_id == lead_id,
            Customer.tenant_id == tenant_id,
            Customer.deleted_at.is_(None),
        )
    ).scalar_one_or_none()
    if customer:
        raise ValueError(
            "Lead possui contrato assinado. Dados do contrato têm obrigação legal "
            "de retenção por 10 anos (Art. 16, I da LGPD). Anonimização bloqueada."
        )

    db.execute(
        update(Lead)
        .where(Lead.id == lead_id, Lead.tenant_id == tenant_id)
        .values(
            name=ANONYMIZED,
            email_encrypted=None,
            phone_encrypted=None,
            cpf_encrypted=None,
            notes=None,
        )
    )

    db.execute(
        update(LeadInteraction)
        .where(
            LeadInteraction.lead_id == lead_id,
            LeadInteraction.tenant_id == tenant_id,
        )
        .values(
            content=ANONYMIZED,
            transcription_text=None,
            audio_url=None,
        )
    )

    db.add(
        AuditLog(
            tenant_id=tenant_id,
            user_id=requested_by_user_id if requested_by_user_id else None,
            action="lgpd_erasure",
            result="success",
            lead_id=lead_id,
            extra={"reason": "Solicitação de direito de exclusão LGPD"},
        )
    )
    db.commit()

    logger.info("[LGPD] Lead %s anonimizado por user %s", lead_id, requested_by_user_id)

    return {
        "lead_id": lead_id,
        "anonymized_at": datetime.now(timezone.utc).isoformat(),
        "fields_removed": [
            "name",
            "email_encrypted",
            "phone_encrypted",
            "cpf_encrypted",
            "notes",
            "interaction_content",
            "transcription_text",
            "audio_url",
        ],
        "fields_retained": [
            "stage",
            "source",
            "score",
            "tags",
            "created_at",
            "development_interest_id",
            "tenant_id",
        ],
    }


def _mask_email(email: str) -> str:
    if not email or "@" not in email:
        return "***"
    local, domain = email.split("@", 1)
    return local[:2] + "***@" + domain


def _mask_phone(phone: str) -> str:
    if not phone:
        return "***"
    digits = "".join(filter(str.isdigit, phone))
    return f"({digits[:2]}) *****-{digits[-4:]}" if len(digits) >= 6 else "***"
