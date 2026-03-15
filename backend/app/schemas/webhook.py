"""Schemas do webhook: payload normalizado e resposta."""
from typing import Literal, Optional

from pydantic import BaseModel, model_validator

from app.models.lead import LeadSourceEnum


class NormalizedLeadPayload(BaseModel):
    """
    Schema interno após normalização de qualquer payload externo.
    Este é o único formato que o WebhookService conhece.
    """
    name: str
    email: Optional[str] = None
    phone: Optional[str] = None
    source: LeadSourceEnum
    external_id: Optional[str] = None
    development_id: int
    tags: list[str] = []
    fgts: bool = False
    investor: bool = False
    utm_source: Optional[str] = None
    utm_medium: Optional[str] = None
    utm_campaign: Optional[str] = None
    raw_payload: dict = {}

    @model_validator(mode="after")
    def check_contact_required(self):
        if not self.email and not self.phone:
            raise ValueError("contact_required")
        if not self.name or len(self.name.strip()) < 2:
            raise ValueError("invalid_name")
        if len(self.name) > 255:
            self.name = self.name[:255]
        return self


class WebhookResponse(BaseModel):
    status: Literal["created", "duplicate"]
    lead_id: int
