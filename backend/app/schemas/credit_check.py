"""Schemas Pydantic v2 para CreditCheck."""
from datetime import datetime
from typing import Optional

from pydantic import BaseModel


class CreditCheckCreate(BaseModel):
    proposal_id: int
    cpf: str  # 11 dígitos


class CreditCheckResponse(BaseModel):
    id: int
    proposal_id: int
    score: Optional[int]
    risk_label: Optional[str]
    status: str
    credits_consumed: int
    consulted_at: Optional[datetime]

    model_config = {"from_attributes": True}
