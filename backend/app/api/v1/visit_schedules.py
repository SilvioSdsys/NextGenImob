"""Endpoints /visit-schedules (compat wrapper sobre modelo Visit)."""
from datetime import date, datetime, time, timezone

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import and_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.rbac import CurrentUser, require_permission
from app.models.lead import Lead, LeadStageEnum
from app.models.lead_interaction import InteractionTypeEnum, LeadInteraction
from app.models.visit import Visit, VisitLocationTypeEnum, VisitStatusEnum
from app.schemas.visit_schedule import (
    VisitScheduleCreate,
    VisitScheduleResponse,
    VisitScheduleUpdate,
)

router = APIRouter(prefix="/visit-schedules", tags=["visit-schedules"])


def _can_view_all(user: CurrentUser) -> bool:
    role = (user.role or "").lower()
    return role in {"admin", "super_admin", "manager", "gerente"} or "leads:reassign" in (user.permissions or [])


def _map_local_tipo_in(local_tipo: str | None) -> VisitLocationTypeEnum | None:
    if not local_tipo:
        return None
    mapping = {
        "empreendimento": VisitLocationTypeEnum.stand,
        "apartamento_modelo": VisitLocationTypeEnum.apartamento_modelo,
        "terreno": VisitLocationTypeEnum.terreno,
        "escritorio": VisitLocationTypeEnum.online,
        "outro": VisitLocationTypeEnum.online,
        "stand": VisitLocationTypeEnum.stand,
        "online": VisitLocationTypeEnum.online,
    }
    if local_tipo not in mapping:
        raise HTTPException(status_code=422, detail="Tipo de local inválido")
    return mapping[local_tipo]


def _map_local_tipo_out(tipo: VisitLocationTypeEnum | None) -> str:
    if tipo == VisitLocationTypeEnum.apartamento_modelo:
        return "apartamento_modelo"
    if tipo == VisitLocationTypeEnum.terreno:
        return "terreno"
    if tipo == VisitLocationTypeEnum.online:
        return "escritorio"
    return "empreendimento"


def _map_status_in(status: str | None) -> VisitStatusEnum | None:
    if status is None:
        return None
    mapping = {
        "agendada": VisitStatusEnum.agendada,
        "confirmada": VisitStatusEnum.agendada,
        "realizada": VisitStatusEnum.realizada,
        "cancelada": VisitStatusEnum.cancelada,
        "nao_compareceu": VisitStatusEnum.cancelada,
        "remarcada": VisitStatusEnum.remarcada,
    }
    if status not in mapping:
        raise HTTPException(status_code=422, detail="Status inválido")
    return mapping[status]


def _map_status_out(status: VisitStatusEnum) -> str:
    return status.value if hasattr(status, "value") else str(status)


def _compose_datetime(d: date, t: time) -> datetime:
    dt = datetime.combine(d, t)
    return dt.replace(tzinfo=timezone.utc)


def _split_datetime(dt: datetime) -> tuple[date, time]:
    local_dt = dt.astimezone(timezone.utc) if dt.tzinfo else dt
    return local_dt.date(), local_dt.time().replace(second=0, microsecond=0)


def _to_response(v: Visit, lead_name: str | None = None) -> VisitScheduleResponse:
    d, t = _split_datetime(v.data_visita)
    return VisitScheduleResponse(
        id=int(v.id),
        lead_id=int(v.lead_id),
        lead_name=lead_name,
        broker_id=int(v.owner_id),
        data_visita=d,
        hora_inicio=t,
        hora_fim=None,
        local_tipo=_map_local_tipo_out(v.tipo_local),
        local_endereco=v.local,
        development_id=v.development_id,
        unit_id=None,
        observacoes=v.observacoes,
        status=_map_status_out(v.status),
        created_at=v.created_at,
    )


async def _get_visit_or_404(visit_id: int, tenant_id: int, db: AsyncSession) -> Visit:
    row = await db.execute(
        select(Visit).where(Visit.id == visit_id, Visit.tenant_id == tenant_id, Visit.deleted_at.is_(None))
    )
    visit = row.scalar_one_or_none()
    if not visit:
        raise HTTPException(status_code=404, detail="Agendamento não encontrado")
    return visit


@router.post("/", response_model=VisitScheduleResponse, status_code=201)
async def criar_agendamento(
    body: VisitScheduleCreate,
    user: CurrentUser = Depends(require_permission("leads:update")),
    db: AsyncSession = Depends(get_db),
):
    dt_inicio = _compose_datetime(body.data_visita, body.hora_inicio)
    if dt_inicio < datetime.now(timezone.utc):
        raise HTTPException(status_code=422, detail="A data da visita não pode ser no passado")

    lead = await db.get(Lead, body.lead_id)
    if not lead or lead.tenant_id != user.tenant_id or lead.deleted_at is not None:
        raise HTTPException(status_code=404, detail="Lead não encontrado")

    owner_id = lead.owner_id or user.user_id
    if not _can_view_all(user) and owner_id != user.user_id:
        raise HTTPException(status_code=403, detail="Sem permissão para agendar visita deste lead")

    visit = Visit(
        tenant_id=user.tenant_id,
        lead_id=body.lead_id,
        owner_id=owner_id,
        development_id=body.development_id or lead.development_interest_id,
        data_visita=dt_inicio,
        local=body.local_endereco,
        tipo_local=_map_local_tipo_in(body.local_tipo),
        observacoes=body.observacoes,
        status=VisitStatusEnum.agendada,
        created_by=user.user_id,
        updated_by=user.user_id,
    )
    db.add(visit)

    interaction = LeadInteraction(
        tenant_id=user.tenant_id,
        lead_id=body.lead_id,
        user_id=user.user_id,
        channel=InteractionTypeEnum.visit,
        content=f"Visita agendada para {body.data_visita.isoformat()} às {body.hora_inicio.isoformat(timespec='minutes')}",
        extra_metadata={
            "visit_date": body.data_visita.isoformat(),
            "hora_inicio": body.hora_inicio.isoformat(timespec="minutes"),
            "hora_fim": body.hora_fim.isoformat(timespec="minutes") if body.hora_fim else None,
            "local_tipo": body.local_tipo,
            "local_endereco": body.local_endereco,
        },
    )
    db.add(interaction)

    if lead.stage == LeadStageEnum.qualified:
        lead.stage = LeadStageEnum.visit_scheduled
        lead.updated_by = user.user_id

    await db.flush()
    await db.refresh(visit)
    return _to_response(visit, lead_name=lead.name)


@router.get("/", response_model=list[VisitScheduleResponse])
async def listar_agendamentos(
    data_inicio: date | None = Query(None),
    data_fim: date | None = Query(None),
    broker_id: int | None = Query(None),
    status: str | None = Query(None),
    user: CurrentUser = Depends(require_permission("leads:read")),
    db: AsyncSession = Depends(get_db),
):
    filters = [Visit.tenant_id == user.tenant_id, Visit.deleted_at.is_(None)]
    if not _can_view_all(user):
        filters.append(Visit.owner_id == user.user_id)
    elif broker_id is not None:
        filters.append(Visit.owner_id == broker_id)
    if status:
        filters.append(Visit.status == _map_status_in(status))
    if data_inicio:
        filters.append(Visit.data_visita >= _compose_datetime(data_inicio, time(0, 0)))
    if data_fim:
        filters.append(Visit.data_visita <= _compose_datetime(data_fim, time(23, 59)))

    rows = await db.execute(
        select(Visit, Lead.name)
        .join(Lead, Lead.id == Visit.lead_id)
        .where(and_(*filters))
        .order_by(Visit.data_visita.asc())
    )
    return [_to_response(v, lead_name=lead_name) for v, lead_name in rows.all()]


@router.get("/lead/{lead_id}", response_model=list[VisitScheduleResponse])
async def agendamentos_do_lead(
    lead_id: int,
    user: CurrentUser = Depends(require_permission("leads:read")),
    db: AsyncSession = Depends(get_db),
):
    filters = [Visit.tenant_id == user.tenant_id, Visit.lead_id == lead_id, Visit.deleted_at.is_(None)]
    if not _can_view_all(user):
        filters.append(Visit.owner_id == user.user_id)
    rows = await db.execute(
        select(Visit, Lead.name)
        .join(Lead, Lead.id == Visit.lead_id)
        .where(and_(*filters))
        .order_by(Visit.data_visita.asc())
    )
    return [_to_response(v, lead_name=lead_name) for v, lead_name in rows.all()]


@router.patch("/{visit_id}", response_model=VisitScheduleResponse)
async def atualizar_agendamento(
    visit_id: int,
    body: VisitScheduleUpdate,
    user: CurrentUser = Depends(require_permission("leads:update")),
    db: AsyncSession = Depends(get_db),
):
    visit = await _get_visit_or_404(visit_id, user.tenant_id, db)
    if not _can_view_all(user) and visit.owner_id != user.user_id:
        raise HTTPException(status_code=403, detail="Sem permissão")

    cur_date, cur_time = _split_datetime(visit.data_visita)
    new_date = body.data_visita or cur_date
    new_time = body.hora_inicio or cur_time
    visit.data_visita = _compose_datetime(new_date, new_time)
    if body.local_tipo is not None:
        visit.tipo_local = _map_local_tipo_in(body.local_tipo)
    if body.local_endereco is not None:
        visit.local = body.local_endereco
    if body.observacoes is not None:
        visit.observacoes = body.observacoes
    if body.status is not None:
        st = _map_status_in(body.status)
        if st is not None:
            visit.status = st
    visit.updated_by = user.user_id

    await db.flush()
    await db.refresh(visit)
    lead = await db.get(Lead, visit.lead_id)
    return _to_response(visit, lead_name=lead.name if lead else None)


@router.delete("/{visit_id}", status_code=204)
async def cancelar_agendamento(
    visit_id: int,
    user: CurrentUser = Depends(require_permission("leads:update")),
    db: AsyncSession = Depends(get_db),
):
    visit = await _get_visit_or_404(visit_id, user.tenant_id, db)
    if not _can_view_all(user) and visit.owner_id != user.user_id:
        raise HTTPException(status_code=403, detail="Sem permissão")
    visit.status = VisitStatusEnum.cancelada
    visit.updated_by = user.user_id
    await db.flush()
    return None

