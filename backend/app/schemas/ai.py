"""Schemas API — Lead scoring AI."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Optional

from pydantic import BaseModel, ConfigDict


class AILeadScoreResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    tenant_id: int
    lead_id: int
    score: float
    temperature: str
    feature_vector: Optional[dict[str, Any]] = None
    model_version: Optional[str] = None
    scored_at: datetime


class AIModelStatusResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    status: str
    version: Optional[str] = None
    accuracy: Optional[float] = None
    trained_on_count: Optional[int] = None
    created_at: Optional[datetime] = None
    message: Optional[str] = None


class SentimentAlertResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    tenant_id: int
    lead_id: int
    interaction_id: int
    sentiment: str
    confidence: float
    summary: Optional[str] = None
    detected_signals: Optional[list] = None
    alert_sent: bool
    alert_sent_at: Optional[datetime] = None
    created_at: datetime


class AttendanceAuditResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    tenant_id: int
    lead_id: int
    user_id: int
    interaction_id: int
    overall_score: float
    score_greeting: Optional[float] = None
    score_qualification: Optional[float] = None
    score_pitch: Optional[float] = None
    score_objection: Optional[float] = None
    score_next_step: Optional[float] = None
    feedback: Optional[str] = None
    improvement_tips: Optional[list] = None
    created_at: datetime


class AtRiskLeadItem(BaseModel):
    lead_id: int
    summary: Optional[str] = None
    detected_signals: Optional[list] = None


class SentimentSummaryResponse(BaseModel):
    distribution: dict[str, int]
    at_risk_leads: list[AtRiskLeadItem]
    period: str
