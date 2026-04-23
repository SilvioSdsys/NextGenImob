"""Schemas Pydantic v2 para Document e checklist."""
from datetime import datetime
from typing import Optional

from pydantic import BaseModel, field_validator


class DocumentCreate(BaseModel):
    """Criado pelo corretor ao montar o checklist da proposta."""

    lead_id: int
    proposal_id: Optional[int] = None
    type: str  # document_type_enum


class DocumentResponse(BaseModel):
    id: int
    lead_id: int
    proposal_id: Optional[int]
    type: str
    file_name: Optional[str]
    file_size_kb: Optional[int]
    file_hash: Optional[str]
    mime_type: Optional[str]
    status: str
    ocr_status: Optional[str]
    ocr_data: Optional[dict]  # CPF sempre mascarado
    ocr_confidence: Optional[float]
    rejection_reason: Optional[str]
    uploaded_by_lead: bool
    validated_by: Optional[int]
    validated_at: Optional[datetime]
    created_at: datetime
    read_url: Optional[str] = None

    model_config = {"from_attributes": True}


class UploadUrlRequest(BaseModel):
    """Corpo da requisição pública POST /documents/upload-url."""

    upload_token: str


class UploadUrlResponse(BaseModel):
    presigned_url: str
    document_id: int
    document_type: str
    expires_in_seconds: int = 900


class ConfirmUploadRequest(BaseModel):
    """Corpo da requisição pública POST /documents/{id}/confirm."""

    upload_token: str
    file_name: str
    file_size_kb: int
    mime_type: str


class DocumentValidateRequest(BaseModel):
    """Override manual de validação pelo corretor/gerente."""

    note: Optional[str] = None


class DocumentRejectRequest(BaseModel):
    rejection_reason: str

    @field_validator("rejection_reason")
    @classmethod
    def reason_not_empty(cls, v: str) -> str:
        v = (v or "").strip()
        if len(v) < 10:
            raise ValueError("rejection_reason deve ter pelo menos 10 caracteres")
        return v


class ChecklistResponse(BaseModel):
    proposal_id: int
    documents: list[DocumentResponse]
    total: int
    validated: int
    pending: int
    rejected: int
    is_complete: bool


class OcrStatusResponse(BaseModel):
    document_id: int
    ocr_status: Optional[str]
    ocr_data: Optional[dict]
    ocr_confidence: Optional[float]
    status: str
    rejection_reason: Optional[str]


class SendLinkResponse(BaseModel):
    status: str  # "queued" ou "sent"
    upload_url: str
    manual_link: str
    whatsapp_queued: bool
    email_queued: bool
