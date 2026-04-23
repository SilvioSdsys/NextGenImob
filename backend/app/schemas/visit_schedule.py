"""Schemas da API /visit-schedules (wrapper sobre Visit)."""
from datetime import date, datetime, time
from typing import Optional

from pydantic import BaseModel, ConfigDict


class VisitScheduleCreate(BaseModel):
    lead_id: int
    data_visita: date
    hora_inicio: time
    hora_fim: Optional[time] = None
    local_tipo: str = "empreendimento"
    local_endereco: Optional[str] = None
    development_id: Optional[int] = None
    unit_id: Optional[int] = None
    observacoes: Optional[str] = None


class VisitScheduleUpdate(BaseModel):
    data_visita: Optional[date] = None
    hora_inicio: Optional[time] = None
    hora_fim: Optional[time] = None
    local_tipo: Optional[str] = None
    local_endereco: Optional[str] = None
    status: Optional[str] = None
    observacoes: Optional[str] = None


class VisitScheduleResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    lead_id: int
    lead_name: Optional[str] = None
    broker_id: int
    data_visita: date
    hora_inicio: time
    hora_fim: Optional[time] = None
    local_tipo: str
    local_endereco: Optional[str] = None
    development_id: Optional[int] = None
    unit_id: Optional[int] = None
    observacoes: Optional[str] = None
    status: str
    created_at: datetime

