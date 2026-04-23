"""Endpoints de agenda de visitas."""
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import and_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.rbac import CurrentUser, require_permission
from app.models.development import Development
from app.models.lead import Lead, LeadStageEnum
from app.models.lead_interaction import InteractionTypeEnum, LeadInteraction
from app.models.visit import Visit, VisitLocationTypeEnum, VisitStatusEnum
from app.schemas.visit import VisitCreate, VisitResponse, VisitStatusUpdate, VisitUpdate, visit_to_response

router = APIRouter(prefix="/visits", tags=["visits"])


def _can_view_all(user: CurrentUser) -> bool:
    role = (user.role or "").lower()
    return role in {"admin", "super_admin", "manager", "gerente"} or "leads:reassign" in (user.permissions or [])


async def _get_visit_or_404(visit_id: int, tenant_id: int, db: AsyncSession) -> Visit:
    row = await db.execute(
        select(Visit).where(Visit.id == visit_id, Visit.tenant_id == tenant_id, Visit.deleted_at.is_(None))
    )
    visit = row.scalar_one_or_none()
    if not visit:
        raise HTTPException(status_code=404, detail="Visita não encontrada")
    return visit


@router.post("/", response_model=VisitResponse, status_code=201)
async def create_visit(
    body: VisitCreate,
    user: CurrentUser = Depends(require_permission("leads:update")),
    db: AsyncSession = Depends(get_db),
):
    if body.data_visita < datetime.now(timezone.utc):
        raise HTTPException(status_code=422, detail="Data da visita não pode estar no passado")
    lead = await db.get(Lead, body.lead_id)
    if not lead or lead.tenant_id != user.tenant_id or lead.deleted_at is not None:
        raise HTTPException(status_code=404, detail="Lead não encontrado")
    if not _can_view_all(user) and lead.owner_id != user.user_id:
        raise HTTPException(status_code=403, detail="Sem permissão para agendar visita deste lead")

    dev_id = body.development_id if body.development_id is not None else lead.development_interest_id
    if dev_id is not None:
        dev_row = await db.execute(
            select(Development.id).where(
                Development.id == dev_id,
                Development.tenant_id == user.tenant_id,
                Development.deleted_at.is_(None),
            )
        )
        if dev_row.scalar_one_or_none() is None:
            dev_id = None

    tipo_enum: VisitLocationTypeEnum | None = None
    if body.tipo_local:
        try:
            tipo_enum = VisitLocationTypeEnum(body.tipo_local)
        except ValueError:
            raise HTTPException(status_code=422, detail="Tipo de local inválido")

    visit = Visit(
        tenant_id=user.tenant_id,
        lead_id=body.lead_id,
        owner_id=body.owner_id,
        development_id=dev_id,
        data_visita=body.data_visita,
        local=body.local,
        tipo_local=tipo_enum,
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
        content=f"Visita agendada para {body.data_visita.isoformat()}",
        extra_metadata={
            "visit_date": body.data_visita.isoformat(),
            "location_type": tipo_enum.value if tipo_enum else None,
            "location": body.local,
            "notes": body.observacoes,
        },
    )
    db.add(interaction)
    if lead.stage != LeadStageEnum.visit_scheduled:
        lead.stage = LeadStageEnum.visit_scheduled
        lead.updated_by = user.user_id
    await db.flush()
    await db.refresh(visit)
    return visit_to_response(visit)


@router.get("/", response_model=list[VisitResponse])
async def list_visits(
    date_from: datetime | None = Query(None),
    date_to: datetime | None = Query(None),
    status: str | None = Query(None),
    owner_id: int | None = Query(None),
    lead_id: int | None = Query(None),
    user: CurrentUser = Depends(require_permission("leads:read")),
    db: AsyncSession = Depends(get_db),
):
    filters = [Visit.tenant_id == user.tenant_id, Visit.deleted_at.is_(None)]
    if not _can_view_all(user):
        filters.append(Visit.owner_id == user.user_id)
    elif owner_id is not None:
        filters.append(Visit.owner_id == owner_id)
    if lead_id is not None:
        filters.append(Visit.lead_id == lead_id)
    if status:
        try:
            filters.append(Visit.status == VisitStatusEnum(status))
        except ValueError:
            raise HTTPException(status_code=422, detail="Status de visita inválido")
    if date_from:
        filters.append(Visit.data_visita >= date_from)
    if date_to:
        filters.append(Visit.data_visita <= date_to)

    rows = await db.execute(select(Visit).where(and_(*filters)).order_by(Visit.data_visita.asc()))
    items = rows.scalars().all()
    return [visit_to_response(i) for i in items]


@router.get("/{visit_id}", response_model=VisitResponse)
async def get_visit(
    visit_id: int,
    user: CurrentUser = Depends(require_permission("leads:read")),
    db: AsyncSession = Depends(get_db),
):
    visit = await _get_visit_or_404(visit_id, user.tenant_id, db)
    if not _can_view_all(user) and visit.owner_id != user.user_id:
        raise HTTPException(status_code=403, detail="Sem permissão")
    return visit_to_response(visit)


@router.patch("/{visit_id}", response_model=VisitResponse)
async def update_visit(
    visit_id: int,
    body: VisitUpdate,
    user: CurrentUser = Depends(require_permission("leads:update")),
    db: AsyncSession = Depends(get_db),
):
    visit = await _get_visit_or_404(visit_id, user.tenant_id, db)
    if not _can_view_all(user) and visit.owner_id != user.user_id:
        raise HTTPException(status_code=403, detail="Sem permissão")
    if body.data_visita is not None:
        if body.data_visita < datetime.now(timezone.utc):
            raise HTTPException(status_code=422, detail="Data da visita não pode estar no passado")
        visit.data_visita = body.data_visita
    if body.local is not None:
        visit.local = body.local
    if body.tipo_local is not None:
        if body.tipo_local == "":
            visit.tipo_local = None
        else:
            try:
                visit.tipo_local = VisitLocationTypeEnum(body.tipo_local)
            except ValueError:
                raise HTTPException(status_code=422, detail="Tipo de local inválido")
    if body.observacoes is not None:
        visit.observacoes = body.observacoes
    if body.status is not None:
        try:
            visit.status = VisitStatusEnum(body.status)
        except ValueError:
            raise HTTPException(status_code=422, detail="Status inválido")
    visit.updated_by = user.user_id
    await db.flush()
    await db.refresh(visit)
    return visit_to_response(visit)


@router.patch("/{visit_id}/status", response_model=VisitResponse)
async def update_visit_status(
    visit_id: int,
    body: VisitStatusUpdate,
    user: CurrentUser = Depends(require_permission("leads:update")),
    db: AsyncSession = Depends(get_db),
):
    visit = await _get_visit_or_404(visit_id, user.tenant_id, db)
    if not _can_view_all(user) and visit.owner_id != user.user_id:
        raise HTTPException(status_code=403, detail="Sem permissão")
    try:
        visit.status = VisitStatusEnum(body.status)
    except ValueError:
        raise HTTPException(status_code=422, detail="Status inválido")
    visit.updated_by = user.user_id
    if visit.status == VisitStatusEnum.realizada:
        lead = await db.get(Lead, visit.lead_id)
        if lead and lead.tenant_id == user.tenant_id and lead.stage == LeadStageEnum.visit_scheduled:
            lead.stage = LeadStageEnum.qualified
            lead.updated_by = user.user_id
    await db.flush()
    await db.refresh(visit)
    return visit_to_response(visit)


@router.delete("/{visit_id}", status_code=204)
async def delete_visit(
    visit_id: int,
    user: CurrentUser = Depends(require_permission("leads:update")),
    db: AsyncSession = Depends(get_db),
):
    visit = await _get_visit_or_404(visit_id, user.tenant_id, db)
    if not _can_view_all(user) and visit.owner_id != user.user_id:
        raise HTTPException(status_code=403, detail="Sem permissão")
    visit.deleted_at = datetime.now(timezone.utc)
    visit.updated_by = user.user_id
    await db.flush()
    return None


@router.get("/lead/{lead_id}", response_model=list[VisitResponse])
async def list_visits_by_lead(
    lead_id: int,
    user: CurrentUser = Depends(require_permission("leads:read")),
    db: AsyncSession = Depends(get_db),
):
    filters = [Visit.tenant_id == user.tenant_id, Visit.lead_id == lead_id, Visit.deleted_at.is_(None)]
    if not _can_view_all(user):
        filters.append(Visit.owner_id == user.user_id)
    rows = await db.execute(select(Visit).where(and_(*filters)).order_by(Visit.data_visita.asc()))
    return [visit_to_response(v) for v in rows.scalars().all()]
