"""Router de contratos: geração PDF, envio para assinatura, webhook Clicksign."""
import json
import logging
from datetime import datetime, timezone

import boto3
from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.database import get_db_public
from app.core.rbac import CurrentUser, get_db, require_permission
from app.middleware.feature_access import require_feature, require_write_access
from app.integrations.clicksign import ClicksignClient, validate_clicksign_hmac
from app.models.contract import Contract
from app.models.billing import CreditTypeEnum
from app.models.lead import Lead
from app.schemas.contract import (
    ContractGenerateRequest,
    ContractResponse,
    SendSignatureRequest,
)
from app.services.contract_service import (
    generate_contract_pdf,
    upload_contract_to_s3,
    validate_contract_preconditions,
)
from app.services.billing_service import debit_credits
from app.services.document_service import generate_read_presigned_url
from app.workers.contract_tasks import finalize_sale

router = APIRouter(prefix="/contracts", tags=["contracts"])
logger = logging.getLogger(__name__)


def _default_signatories(lead_name: str, lead_email: str) -> list[dict]:
    return [
        {
            "name": lead_name,
            "email": lead_email or "comprador@email.com",
            "cpf": "***masked***",
            "role": "buyer",
        }
    ]


def _to_contract_response(
    contract: Contract, read_url: str | None = None
) -> ContractResponse:
    resp = ContractResponse(
        id=contract.id,
        proposal_id=contract.proposal_id,
        lead_id=contract.lead_id,
        unit_id=contract.unit_id,
        status=contract.status,
        pdf_hash=contract.pdf_hash,
        signatories=contract.signatories or [],
        clicksign_envelope_id=contract.clicksign_envelope_id,
        sent_for_signature_at=contract.sent_for_signature_at,
        fully_signed_at=contract.fully_signed_at,
        cancelled_at=contract.cancelled_at,
        cancellation_reason=contract.cancellation_reason,
        credit_risk_override=contract.credit_risk_override,
        created_at=contract.created_at,
        read_url=read_url,
    )
    erp_url = getattr(settings, "ERP_WEBHOOK_URL", "")
    if not erp_url:
        resp.erp_webhook_status = "not_configured"
    elif contract.status == "fully_signed":
        resp.erp_webhook_status = "pending"
    else:
        resp.erp_webhook_status = "pending"
    return resp


async def _get_contract_for_tenant(
    contract_id: int, tenant_id: int, db: AsyncSession
) -> Contract:
    result = await db.execute(
        select(Contract).where(
            Contract.id == contract_id,
            Contract.tenant_id == tenant_id,
            Contract.deleted_at.is_(None),
        )
    )
    contract = result.scalar_one_or_none()
    if not contract:
        raise HTTPException(status_code=404, detail={"error": "contract_not_found"})
    return contract


@router.post("/generate", response_model=ContractResponse, status_code=201)
async def generate_contract(
    body: ContractGenerateRequest,
    user: CurrentUser = Depends(require_permission("contracts:generate")),
    db: AsyncSession = Depends(get_db),
    _: None = Depends(require_feature("digital_closing")),
    __: None = Depends(require_write_access()),
):
    """Gera PDF do contrato. Pré-condições: proposta aprovada, docs validados, crédito OK."""
    proposal, unit, development, _docs = await validate_contract_preconditions(
        proposal_id=body.proposal_id,
        tenant_id=user.tenant_id,
        user_permissions=user.permissions,
        db=db,
    )

    existing = await db.execute(
        select(Contract).where(
            Contract.proposal_id == body.proposal_id,
            Contract.tenant_id == user.tenant_id,
            Contract.deleted_at.is_(None),
            Contract.status != "cancelled",
        )
    )
    if existing.scalar_one_or_none():
        raise HTTPException(
            status_code=409,
            detail={
                "error": "contract_already_exists",
                "message": "Já existe um contrato para esta proposta.",
            },
        )

    lead = await db.get(Lead, proposal.lead_id)
    lead_name = lead.name if lead else "Comprador"
    lead_email = ""
    if lead and lead.email_encrypted:
        from app.core.encryption import decrypt_value
        try:
            lead_email = decrypt_value(lead.email_encrypted) or ""
        except Exception:
            pass

    signatories_data = body.signatories or []
    signatories = (
        [s.model_dump() for s in signatories_data]
        if signatories_data
        else _default_signatories(lead_name, lead_email)
    )
    for s in signatories:
        if s.get("cpf") and s["cpf"] != "***masked***":
            s["cpf"] = "***masked***"

    contract = Contract(
        tenant_id=user.tenant_id,
        proposal_id=body.proposal_id,
        lead_id=proposal.lead_id,
        unit_id=proposal.unit_id,
        status="draft",
        signatories=signatories,
        created_by=user.user_id,
    )
    if body.credit_risk_override:
        contract.credit_risk_override = True
        contract.credit_risk_override_by = user.user_id
        contract.credit_risk_override_reason = body.credit_risk_override_reason
    db.add(contract)
    await db.commit()
    await db.refresh(contract)

    pdf_bytes = generate_contract_pdf(
        proposal=proposal,
        unit=unit,
        development=development,
        lead_name=lead_name,
        lead_email=lead_email,
        tenant_name=f"Tenant #{user.tenant_id}",
    )
    s3_key, pdf_hash = upload_contract_to_s3(
        pdf_bytes, user.tenant_id, contract.id
    )
    contract.s3_key = s3_key
    contract.pdf_hash = pdf_hash
    await db.commit()
    await db.refresh(contract)

    logger.info(
        "Contract generated: id=%s, proposal=%s, hash=%s...",
        contract.id,
        body.proposal_id,
        (pdf_hash or "")[:8],
    )
    read_url = generate_read_presigned_url(s3_key)
    return _to_contract_response(contract, read_url=read_url)


@router.get("/by-proposal/{proposal_id}", response_model=ContractResponse | None, status_code=200)
async def get_contract_by_proposal(
    proposal_id: int,
    user: CurrentUser = Depends(require_permission("contracts:read")),
    db: AsyncSession = Depends(get_db),
):
    """Retorna o contrato (não cancelado) da proposta, se existir."""
    result = await db.execute(
        select(Contract).where(
            Contract.proposal_id == proposal_id,
            Contract.tenant_id == user.tenant_id,
            Contract.deleted_at.is_(None),
            Contract.status != "cancelled",
        )
    )
    contract = result.scalar_one_or_none()
    if not contract:
        return None
    read_url = None
    if contract.s3_key:
        try:
            read_url = generate_read_presigned_url(contract.s3_key)
        except Exception:
            pass
    return _to_contract_response(contract, read_url=read_url)


@router.get("/{contract_id}", response_model=ContractResponse)
async def get_contract(
    contract_id: int,
    user: CurrentUser = Depends(require_permission("contracts:read")),
    db: AsyncSession = Depends(get_db),
):
    contract = await _get_contract_for_tenant(contract_id, user.tenant_id, db)
    read_url = None
    if contract.s3_key:
        try:
            read_url = generate_read_presigned_url(contract.s3_key)
        except Exception:
            pass
    return _to_contract_response(contract, read_url=read_url)


@router.post("/{contract_id}/send-signature", response_model=ContractResponse)
async def send_for_signature(
    contract_id: int,
    body: SendSignatureRequest,
    user: CurrentUser = Depends(require_permission("contracts:sign_request")),
    db: AsyncSession = Depends(get_db),
    _: None = Depends(require_feature("digital_closing")),
    __: None = Depends(require_write_access()),
):
    """Envia contrato para assinatura digital (Clicksign)."""
    contract = await _get_contract_for_tenant(contract_id, user.tenant_id, db)
    if contract.status != "draft":
        raise HTTPException(
            status_code=422,
            detail={"error": "contract_not_draft", "status": contract.status},
        )
    if not contract.s3_key:
        raise HTTPException(
            status_code=422,
            detail={"error": "contract_pdf_not_generated"},
        )

    # Billing: debitar crédito de assinatura antes do envio.
    ok = await debit_credits(
        tenant_id=user.tenant_id,
        credit_type=CreditTypeEnum.signature,
        amount=1,
        reference_type="contract",
        reference_id=contract.id,
        description="Débito prévio para envio de assinatura (Clicksign)",
        user_id=user.user_id,
        db=db,
    )
    if not ok:
        raise HTTPException(
            status_code=402,
            detail={"error": "insufficient_credits", "credit_type": "signature"},
        )

    s3 = boto3.client(
        "s3",
        aws_access_key_id=settings.AWS_ACCESS_KEY_ID,
        aws_secret_access_key=settings.AWS_SECRET_ACCESS_KEY,
        region_name=settings.AWS_REGION,
    )
    obj = s3.get_object(Bucket=settings.AWS_S3_BUCKET, Key=contract.s3_key)
    pdf_bytes = obj["Body"].read()

    clicksign_signatories = [
        {
            "name": sig["name"],
            "email": sig["email"],
            "cpf_digits": "".join(c for c in sig.get("cpf", "") if c.isdigit()),
            "role": sig.get("role", "buyer"),
        }
        for sig in contract.signatories
    ]

    client = ClicksignClient()
    result = client.create_envelope(
        pdf_bytes=pdf_bytes,
        pdf_filename=f"contrato_{contract_id}.pdf",
        signatories=clicksign_signatories,
        message=body.message or "Por favor, assine o contrato de compra e venda.",
        deadline_at=body.deadline_at,
    )

    contract.clicksign_envelope_id = result["envelope_id"]
    contract.status = "sent_for_signature"
    contract.sent_for_signature_at = datetime.now(timezone.utc)
    updated_sigs = []
    for sig, cs in zip(
        contract.signatories,
        result.get("signatories", []),
    ):
        updated_sigs.append({**sig, "clicksign_key": cs.get("key")})
    contract.signatories = updated_sigs
    contract.updated_by = user.user_id
    await db.commit()
    await db.refresh(contract)

    logger.info(
        "Contract %s sent for signature: envelope=%s",
        contract_id,
        result["envelope_id"],
    )
    return _to_contract_response(contract)


@router.post("/webhook/signed")
async def clicksign_webhook(
    request: Request,
    db: AsyncSession = Depends(get_db_public),
):
    """Webhook público Clicksign. Valida HMAC; processa eventos sign/close/cancel/deadline."""
    raw_body = await request.body()
    received_hmac = request.headers.get("X-Clicksign-Hmac-Sha256", "")

    if not validate_clicksign_hmac(raw_body, received_hmac):
        logger.warning("Clicksign webhook HMAC invalid from %s", request.client.host)
        return {"status": "ok"}

    try:
        payload = json.loads(raw_body)
    except Exception:
        return {"status": "ok"}

    event = payload.get("event", {})
    event_name = event.get("name", "")
    list_key = payload.get("list", {}).get("key", "")
    doc_key = payload.get("document", {}).get("key", "")

    keys_to_try = [list_key, doc_key] if list_key != doc_key else [list_key or doc_key]
    if not any(keys_to_try):
        return {"status": "ok"}

    result = await db.execute(
        select(Contract).where(
            Contract.clicksign_envelope_id.in_(keys_to_try),
            Contract.deleted_at.is_(None),
        )
    )
    contract = result.scalar_one_or_none()
    if not contract:
        logger.warning("Clicksign webhook: no contract for key=%s", keys_to_try)
        return {"status": "ok"}

    now = datetime.now(timezone.utc)

    if event_name == "sign":
        signer_key = event.get("signer_key") or event.get("signerKey", "")
        updated_sigs = []
        for sig in contract.signatories:
            if sig.get("clicksign_key") == signer_key:
                updated_sigs.append({**sig, "signed_at": now.isoformat()})
            else:
                updated_sigs.append(sig)
        contract.signatories = updated_sigs
        all_signed = all(s.get("signed_at") for s in updated_sigs)
        if all_signed:
            contract.status = "fully_signed"
            contract.fully_signed_at = now
            await db.commit()
            finalize_sale.delay(contract.id)
        else:
            contract.status = "partially_signed"
            await db.commit()
        logger.info(
            "Clicksign sign: contract=%s, all_signed=%s",
            contract.id,
            all_signed,
        )

    elif event_name == "close":
        if contract.status != "fully_signed":
            contract.status = "fully_signed"
            contract.fully_signed_at = now
            await db.commit()
            finalize_sale.delay(contract.id)

    elif event_name in ("cancel", "deadline"):
        contract.status = "cancelled"
        contract.cancelled_at = now
        contract.cancellation_reason = f"Clicksign event: {event_name}"
        await db.commit()
        logger.info("Contract %s cancelled via Clicksign: %s", contract.id, event_name)

    return {"status": "ok"}
