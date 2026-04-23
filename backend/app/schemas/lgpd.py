"""Schemas Pydantic — API LGPD."""
from __future__ import annotations

from datetime import datetime
from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, EmailStr, Field


class LGPDPublicRequestCreate(BaseModel):
    tenant_id: int = Field(..., ge=1)
    request_type: Literal["access", "erasure", "portability", "objection"]
    email: EmailStr


class LGPDRequestUpdate(BaseModel):
    status: Optional[str] = None
    rejection_reason: Optional[str] = None


class LGPDRequestOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    tenant_id: int
    lead_id: Optional[int] = None
    customer_id: Optional[int] = None
    request_type: str
    status: str
    requested_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    requester_email: Optional[str] = None
    rejection_reason: Optional[str] = None
    report_s3_key: Optional[str] = None
    processed_by: Optional[int] = None
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None
