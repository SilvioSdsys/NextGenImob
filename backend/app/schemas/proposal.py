"""Schemas Pydantic v2 para propostas."""
from datetime import datetime
from decimal import Decimal
from typing import Any, Optional

from pydantic import BaseModel


class BalloonItem(BaseModel):
    date: str  # ISO date: "2026-06-01"
    value: Decimal


class ProposalCreate(BaseModel):
    lead_id: int
    unit_id: int
    entry_value: Decimal
    entry_percent: Decimal
    monthly_installments: int
    monthly_value: Decimal
    balloon_schedule: list[BalloonItem] = []
    keys_value: Optional[Decimal] = None
    total_value: Decimal
    discount_percent: Decimal = Decimal("0")
    notes: Optional[str] = None
    observacoes: Optional[str] = None
    validade_proposta: Optional[datetime] = None
    forma_pagamento: Optional[str] = None
    banco_financiamento: Optional[str] = None


class ProposalSimulate(BaseModel):
    """Mesmo payload que ProposalCreate, mas sem lead_id (não salva)."""
    unit_id: int
    entry_value: Decimal
    entry_percent: Decimal
    monthly_installments: int
    monthly_value: Decimal
    balloon_schedule: list[BalloonItem] = []
    keys_value: Optional[Decimal] = None
    total_value: Decimal
    discount_percent: Decimal = Decimal("0")


class ProposalReject(BaseModel):
    rejection_reason: str


class ProposalResponse(BaseModel):
    id: int
    lead_id: int
    lead_name: Optional[str] = None
    broker_name: Optional[str] = None
    unit_id: int
    broker_id: int
    entry_value: Decimal
    entry_percent: Decimal
    monthly_installments: int
    monthly_value: Decimal
    balloon_schedule: list[Any] = []
    keys_value: Optional[Decimal] = None
    total_value: Decimal
    discount_value: Decimal
    discount_percent: Decimal
    status: str
    approved_by: Optional[int] = None
    approved_at: Optional[datetime] = None
    rejection_reason: Optional[str] = None
    numero_proposta: Optional[str] = None
    observacoes: Optional[str] = None
    validade_proposta: Optional[datetime] = None
    forma_pagamento: Optional[str] = None
    banco_financiamento: Optional[str] = None
    aprovado_por: Optional[int] = None
    aprovado_em: Optional[datetime] = None
    rejeitado_por: Optional[int] = None
    rejeitado_em: Optional[datetime] = None
    motivo_rejeicao: Optional[str] = None
    pdf_url: Optional[str] = None
    notes: Optional[str] = None
    created_at: datetime
    unit_number: Optional[str] = None
    development_name: Optional[str] = None

    model_config = {"from_attributes": True}


class SimulationResponse(BaseModel):
    """Retorno do endpoint /proposals/simulate."""
    is_valid: bool
    requires_approval: bool
    requires_admin: bool
    errors: list[dict]
    total_computed: Decimal
    summary: dict


class PaginatedProposalsResponse(BaseModel):
    items: list[ProposalResponse]
    total: int
    page: int
    page_size: int
    pages: int
