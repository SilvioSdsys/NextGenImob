"""Schemas Pydantic v2 da roleta."""
from datetime import datetime, time
from enum import Enum
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field


class DistributionMode(str, Enum):
    round_robin = "round_robin"
    performance = "performance"
    availability = "availability"
    specialty = "specialty"


class BrokerConfig(BaseModel):
    user_id: int
    active: bool = True
    order: int = 0
    specialties: list[str] = []


class RouletteConfigCreate(BaseModel):
    development_id: int
    brokers: list[BrokerConfig]
    timeout_seconds: int = Field(120, ge=30, le=600)
    distribution_mode: DistributionMode = DistributionMode.round_robin
    is_active: bool = True
    working_hours_start: Optional[time] = None
    working_hours_end: Optional[time] = None
    weekend_active: bool = False


class RouletteConfigResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    tenant_id: int
    development_id: int
    brokers: list[dict]
    timeout_seconds: int
    distribution_mode: str
    is_active: bool
    working_hours_start: Optional[time] = None
    working_hours_end: Optional[time] = None
    weekend_active: bool
    created_at: datetime
    updated_at: datetime


class AcceptResponse(BaseModel):
    assignment_id: int
    lead_id: int
    lead_name: str
    whatsapp_link: str
    accepted_at: datetime


class RejectRequest(BaseModel):
    reason: Optional[str] = Field(None, max_length=255)


class PendingAssignmentItem(BaseModel):
    assignment_id: int
    lead_id: int
    lead_name: str
    broker_name: str
    assigned_at: datetime
    expires_at: datetime
    seconds_remaining: int
    attempt_number: int


class NextBrokerInfo(BaseModel):
    user_id: int
    name: str
    position_in_queue: int


class QueueStatusResponse(BaseModel):
    pending_assignments: list[PendingAssignmentItem]
    next_broker: Optional[NextBrokerInfo] = None
    leads_waiting: int
    config: RouletteConfigResponse


class AssignmentHistoryItem(BaseModel):
    id: int
    lead_id: int
    user_id: int
    status: str
    assigned_at: datetime
    responded_at: Optional[datetime] = None
    attempt_number: int


class PaginatedAssignmentsResponse(BaseModel):
    items: list[AssignmentHistoryItem]
    total: int
    page: int
    page_size: int
    pages: int
