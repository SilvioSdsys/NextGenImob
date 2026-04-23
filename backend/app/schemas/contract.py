"""Schemas Pydantic v2 para Contract."""
from datetime import datetime
from typing import Optional

from pydantic import BaseModel


class SignatoryInput(BaseModel):
    name: str
    email: str
    cpf: str = ""
    role: str = "buyer"


class ContractGenerateRequest(BaseModel):
    proposal_id: int
    signatories: Optional[list[SignatoryInput]] = None
    credit_risk_override: bool = False
    credit_risk_override_reason: Optional[str] = None


class SendSignatureRequest(BaseModel):
    message: Optional[str] = None
    deadline_at: Optional[str] = None


class CreditOverrideRequest(BaseModel):
    reason: Optional[str] = None


class ContractResponse(BaseModel):
    id: int
    proposal_id: int
    lead_id: int
    unit_id: int
    status: str
    pdf_hash: Optional[str]
    signatories: list
    clicksign_envelope_id: Optional[str]
    sent_for_signature_at: Optional[datetime]
    fully_signed_at: Optional[datetime]
    cancelled_at: Optional[datetime]
    cancellation_reason: Optional[str]
    credit_risk_override: bool
    created_at: datetime
    read_url: Optional[str] = None
    erp_webhook_status: str = "not_configured"

    model_config = {"from_attributes": True}
