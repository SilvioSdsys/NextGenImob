"""Schemas Pydantic v2 para Leads e Interações."""
import re
from datetime import datetime
from enum import Enum
from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, EmailStr, field_validator, model_validator


# ─── Enums ─────────────────────────────────────────────────────────────────
class LeadStage(str, Enum):
    new = "new"
    contacted = "contacted"
    qualified = "qualified"
    visit_scheduled = "visit_scheduled"
    visiting = "visiting"
    proposal = "proposal"
    negotiating = "negotiating"
    won = "won"
    lost = "lost"


class LeadSource(str, Enum):
    facebook = "facebook"
    instagram = "instagram"
    vivareal = "vivareal"
    zapimoveis = "zapimoveis"
    olx = "olx"
    site = "site"
    whatsapp = "whatsapp"
    manual = "manual"
    indicacao = "indicacao"
    outro = "outro"


class ScoreLabel(str, Enum):
    cold = "cold"
    warm = "warm"
    hot = "hot"
    urgent = "urgent"


# ─── Lead Create / Update ───────────────────────────────────────────────────
class LeadCreate(BaseModel):
    name: str
    email: Optional[EmailStr] = None
    phone: Optional[str] = None
    source: LeadSource = LeadSource.manual
    development_id: Optional[int] = None
    tags: list[str] = []
    fgts: bool = False
    investor: bool = False
    notes: Optional[str] = None
    utm_source: Optional[str] = None
    utm_medium: Optional[str] = None
    utm_campaign: Optional[str] = None

    @model_validator(mode="after")
    def check_contact(self):
        if not self.email and not self.phone:
            raise ValueError("Pelo menos um de email ou phone é obrigatório")
        return self

    @field_validator("name")
    @classmethod
    def name_length(cls, v: str) -> str:
        if len(v) < 2 or len(v) > 255:
            raise ValueError("name deve ter entre 2 e 255 caracteres")
        return v

    @field_validator("phone")
    @classmethod
    def phone_format(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        digits = re.sub(r"\D", "", v)
        if len(digits) < 10:
            raise ValueError("phone inválido")
        return v


class LeadUpdate(BaseModel):
    name: Optional[str] = None
    tags: Optional[list[str]] = None
    fgts: Optional[bool] = None
    investor: Optional[bool] = None
    notes: Optional[str] = None


class ChangeStageBody(BaseModel):
    """Body do PATCH /leads/{id}/stage — front envia { \"new_stage\": \"visit_scheduled\" }."""

    new_stage: LeadStage


# ─── Lead Response (mascarado) ───────────────────────────────────────────────
def _mask_email(email: Optional[str]) -> Optional[str]:
    if not email or "@" not in email:
        return None
    local, domain = email.split("@", 1)
    if len(local) <= 1:
        masked = (local[0] if local else "*") + "***"
    else:
        masked = local[0] + "*" * (len(local) - 1)
    return f"{masked}@{domain}"


def _mask_phone(phone: Optional[str]) -> Optional[str]:
    if not phone:
        return None
    digits = re.sub(r"\D", "", phone)
    if len(digits) < 4:
        return "****"
    return "(" + digits[:2] + ") *****-" + digits[-4:]


class LeadResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    email_masked: Optional[str] = None
    phone_masked: Optional[str] = None
    source: LeadSource
    stage: LeadStage
    owner_id: Optional[int] = None
    owner_name: Optional[str] = None
    development_id: Optional[int] = None
    score: Optional[int] = None
    score_label: Optional[ScoreLabel] = None
    tags: list[str]
    fgts: bool
    investor: bool
    last_contact_at: Optional[datetime] = None
    created_at: datetime
    latest_sentiment: Optional[str] = None


class LeadInteractionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    lead_id: int
    user_id: int
    type: str
    body: Optional[str] = None
    audio_url: Optional[str] = None
    transcription_status: Optional[str] = None
    transcription_text: Optional[str] = None
    metadata: Optional[dict] = None
    created_at: datetime


class LeadDetailResponse(LeadResponse):
    notes: Optional[str] = None
    utm_source: Optional[str] = None
    utm_medium: Optional[str] = None
    utm_campaign: Optional[str] = None
    interactions: list[LeadInteractionResponse] = []


class LeadRevealResponse(BaseModel):
    lead_id: int
    email: Optional[str] = None
    phone: Optional[str] = None
    revealed_at: datetime
    expires_at: datetime


class PaginatedLeadsResponse(BaseModel):
    items: list[LeadResponse]
    total: int
    page: int
    page_size: int
    pages: int


# ─── Interaction Create ─────────────────────────────────────────────────────
class InteractionCreate(BaseModel):
    type: str
    body: Optional[str] = None
    metadata: Optional[dict] = None


class AudioUploadResponse(BaseModel):
    interaction_id: int
    status: Literal["processing"]


class TranscriptionStatusResponse(BaseModel):
    interaction_id: int
    transcription_status: Optional[
        Literal["pending", "processing", "completed", "failed", "done"]
    ] = None
    transcription_text: Optional[str] = None
