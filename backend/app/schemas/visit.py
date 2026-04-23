"""Schemas de visitas (agenda)."""
from datetime import datetime
from typing import TYPE_CHECKING, Optional

from pydantic import BaseModel, ConfigDict

if TYPE_CHECKING:
    from app.models.visit import Visit


class VisitCreate(BaseModel):
    lead_id: int
    owner_id: int
    development_id: Optional[int] = None
    data_visita: datetime
    local: Optional[str] = None
    tipo_local: Optional[str] = None
    observacoes: Optional[str] = None


class VisitUpdate(BaseModel):
    data_visita: Optional[datetime] = None
    local: Optional[str] = None
    tipo_local: Optional[str] = None
    observacoes: Optional[str] = None
    status: Optional[str] = None


class VisitStatusUpdate(BaseModel):
    status: str


class VisitResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    lead_id: int
    owner_id: int
    development_id: Optional[int] = None
    data_visita: datetime
    local: Optional[str] = None
    tipo_local: Optional[str] = None
    observacoes: Optional[str] = None
    status: str
    created_at: datetime
    updated_at: datetime


def visit_to_response(visit: "Visit") -> VisitResponse:
    """Monta o DTO sem usar `__dict__` do ORM (evita `_sa_instance_state` e 500 no FastAPI)."""
    tl = visit.tipo_local
    tipo_str = tl.value if tl is not None and hasattr(tl, "value") else (str(tl) if tl is not None else None)
    st = visit.status
    status_str = st.value if hasattr(st, "value") else str(st)
    return VisitResponse(
        id=int(visit.id),
        lead_id=int(visit.lead_id),
        owner_id=int(visit.owner_id),
        development_id=visit.development_id,
        data_visita=visit.data_visita,
        local=visit.local,
        tipo_local=tipo_str,
        observacoes=visit.observacoes,
        status=status_str,
        created_at=visit.created_at,
        updated_at=visit.updated_at,
    )
