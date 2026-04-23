"""Schemas Pydantic — API de financiamento."""
from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Any, Optional

from pydantic import BaseModel, ConfigDict, Field


class StartFinancingRequest(BaseModel):
    modality: str = "fgts_poupanca"


class UpdateStatusRequest(BaseModel):
    status: str
    notes: Optional[str] = None
    approved_value: Optional[float] = None
    interest_rate: Optional[float] = None
    term_months: Optional[int] = None
    bank_process_id: Optional[str] = None
    bank_name: Optional[str] = None


class QueryFGTSRequest(BaseModel):
    cpf: str = Field(..., description="CPF apenas dígitos ou com máscara")


class ValidateDocRequest(BaseModel):
    approved: bool
    rejection_reason: Optional[str] = None


class FinancingProcessOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    tenant_id: int
    customer_id: int
    modality: str
    status: str
    bank_name: Optional[str] = None
    bank_process_id: Optional[str] = None
    requested_value: Optional[Decimal] = None
    approved_value: Optional[Decimal] = None
    interest_rate: Optional[Decimal] = None
    term_months: Optional[int] = None
    fgts_balance: Optional[Decimal] = None
    fgts_queried_at: Optional[datetime] = None
    bank_notes: Optional[str] = None
    responsible_id: Optional[int] = None
    submitted_to_bank_at: Optional[datetime] = None
    bank_approved_at: Optional[datetime] = None
    credit_released_at: Optional[datetime] = None
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None


class FinancingDocumentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    process_id: int
    doc_type: str
    label: str
    is_required: bool
    status: str
    s3_key: Optional[str] = None
    rejection_reason: Optional[str] = None
    validated_at: Optional[datetime] = None
    validated_by: Optional[int] = None
    created_at: Optional[datetime] = None


class FinancingTimelineOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    process_id: int
    event_type: str
    description: str
    created_by: Optional[int] = None
    event_metadata: Optional[dict[str, Any]] = None
    created_at: Optional[datetime] = None


class FinancingDetailResponse(BaseModel):
    process: FinancingProcessOut
    documents: list[FinancingDocumentOut]
    timeline: list[FinancingTimelineOut]
    upload_links: Optional[list[dict[str, Any]]] = None
