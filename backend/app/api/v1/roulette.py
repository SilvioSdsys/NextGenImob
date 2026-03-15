"""
Endpoints da roleta: accept, reject, config, queue, history, heartbeat.
"""
from datetime import datetime, date, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.rbac import CurrentUser, get_db, require_permission
from app.models.lead import Lead, LeadStageEnum
from app.models.roulette import (
    RouletteConfig,
    RouletteAssignment,
    AssignmentStatusEnum,
    DistributionModeEnum,
)
from app.models.lead_interaction import LeadInteraction, InteractionTypeEnum
from app.schemas.roulette import (
    RouletteConfigCreate,
    RouletteConfigResponse,
    AcceptResponse,
    RejectRequest,
    QueueStatusResponse,
    PendingAssignmentItem,
    NextBrokerInfo,
    PaginatedAssignmentsResponse,
    AssignmentHistoryItem,
)
from app.services.roulette_service import RouletteService
from app.services.zapi_service import ZAPIService
from app.workers.celery_app import celery_app

router = APIRouter(prefix="/roulette", tags=["roulette"])


def _broker_display_name(user_id: int) -> str:
    return f"Corretor {user_id}"


def _decrypt_phone(lead: Lead) -> Optional[str]:
    if not lead.phone_encrypted:
        return None
    try:
        import base64
        from app.core.encryption import _get_fernet
        f = _get_fernet()
        raw = base64.b64decode(lead.phone_encrypted.encode("ascii"))
        return f.decrypt(raw).decode("utf-8")
    except Exception:
        return None


@router.post("/accept/{assignment_id}", response_model=AcceptResponse)
async def accept_lead(
    assignment_id: int,
    user: CurrentUser = Depends(require_permission("leads:update")),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(RouletteAssignment).where(RouletteAssignment.id == assignment_id).with_for_update()
    )
    assignment = result.scalar_one_or_none()
    if not assignment:
        raise HTTPException(404, detail="Atribuição não encontrada")
    if assignment.user_id != user.user_id:
        raise HTTPException(403, detail="Apenas o corretor notificado pode aceitar")
    if assignment.status != AssignmentStatusEnum.pending:
        if assignment.status == AssignmentStatusEnum.accepted:
            raise HTTPException(409, detail={"error": "already_accepted"})
        if assignment.status == AssignmentStatusEnum.expired:
            raise HTTPException(410, detail={"error": "assignment_expired"})
        if assignment.status == AssignmentStatusEnum.rejected:
            raise HTTPException(409, detail={"error": "already_rejected"})
    if assignment.expires_at and assignment.expires_at.replace(tzinfo=timezone.utc) < datetime.now(timezone.utc):
        raise HTTPException(410, detail={"error": "assignment_expired"})
    lead_result = await db.execute(select(Lead).where(Lead.id == assignment.lead_id))
    lead = lead_result.scalar_one_or_none()
    if not lead:
        raise HTTPException(404, detail="Lead não encontrado")
    assignment.status = AssignmentStatusEnum.accepted
    assignment.responded_at = datetime.now(timezone.utc)
    lead.owner_id = user.user_id
    lead.stage = LeadStageEnum.contacted
    lead.updated_by = user.user_id
    interaction = LeadInteraction(
        tenant_id=lead.tenant_id,
        lead_id=lead.id,
        user_id=user.user_id,
        channel=InteractionTypeEnum.system,
        content=f"Lead aceito por {_broker_display_name(user.user_id)} via roleta. Tentativa #{assignment.attempt_number}.",
    )
    db.add(interaction)
    await db.flush()
    if assignment.celery_task_id:
        try:
            celery_app.control.revoke(assignment.celery_task_id, terminate=False)
        except Exception:
            pass
    phone_e164 = _decrypt_phone(lead)
    welcome_msg = "Olá! Vi seu interesse no empreendimento. Posso te ajudar?"
    whatsapp_link = ZAPIService().get_whatsapp_link(phone_e164 or "", welcome_msg) if phone_e164 else ""
    broker_name = _broker_display_name(user.user_id)
    try:
        ZAPIService().send_welcome_message(phone_e164 or "", lead.name, broker_name)
    except Exception:
        pass
    return AcceptResponse(
        assignment_id=assignment.id,
        lead_id=lead.id,
        lead_name=lead.name,
        whatsapp_link=whatsapp_link or "",
        accepted_at=assignment.responded_at or datetime.now(timezone.utc),
    )


@router.post("/reject/{assignment_id}", status_code=200)
async def reject_lead(
    assignment_id: int,
    body: Optional[RejectRequest] = None,
    user: CurrentUser = Depends(require_permission("leads:update")),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(RouletteAssignment).where(RouletteAssignment.id == assignment_id).with_for_update()
    )
    assignment = result.scalar_one_or_none()
    if not assignment:
        raise HTTPException(404, detail="Atribuição não encontrada")
    if assignment.user_id != user.user_id:
        raise HTTPException(403, detail="Apenas o corretor notificado pode recusar")
    if assignment.status != AssignmentStatusEnum.pending:
        raise HTTPException(409, detail="Atribuição já respondida ou expirada")
    assignment.status = AssignmentStatusEnum.rejected
    assignment.responded_at = datetime.now(timezone.utc)
    assignment.rejection_reason = (body.reason[:255] if body and body.reason else None)
    await db.flush()
    svc = RouletteService(db)
    await svc.mark_broker_temporarily_unavailable(assignment.tenant_id, assignment.user_id, 1800)
    skip_q = (
        select(RouletteAssignment.user_id)
        .where(
            RouletteAssignment.lead_id == assignment.lead_id,
            RouletteAssignment.status.in_([AssignmentStatusEnum.expired, AssignmentStatusEnum.rejected]),
        )
        .distinct()
    )
    skip_result = await db.execute(skip_q)
    skip_ids = [r[0] for r in skip_result.all()]
    from app.workers.roulette_tasks import assign_lead_to_roulette
    assign_lead_to_roulette.delay(assignment.lead_id, skip_user_ids=skip_ids)
    return {"status": "rejected", "next_broker_notified": True}


@router.post("/config", response_model=RouletteConfigResponse, status_code=201)
async def upsert_roulette_config(
    data: RouletteConfigCreate,
    user: CurrentUser = Depends(require_permission("leads:reassign")),
    db: AsyncSession = Depends(get_db),
):
    tenant_id = user.tenant_id
    result = await db.execute(
        select(RouletteConfig).where(
            RouletteConfig.tenant_id == tenant_id,
            RouletteConfig.development_id == data.development_id,
            RouletteConfig.deleted_at.is_(None),
        )
    )
    existing = result.scalar_one_or_none()
    brokers_json = [b.model_dump() for b in data.brokers]
    if existing:
        existing.brokers = brokers_json
        existing.timeout_seconds = data.timeout_seconds
        existing.distribution_mode = DistributionModeEnum(data.distribution_mode.value)
        existing.is_active = data.is_active
        existing.working_hours_start = data.working_hours_start
        existing.working_hours_end = data.working_hours_end
        existing.weekend_active = data.weekend_active
        existing.updated_by = user.user_id
        await db.flush()
        await db.refresh(existing)
        return RouletteConfigResponse(
            id=existing.id,
            tenant_id=existing.tenant_id,
            development_id=existing.development_id,
            brokers=existing.brokers,
            timeout_seconds=existing.timeout_seconds,
            distribution_mode=existing.distribution_mode.value,
            is_active=existing.is_active,
            working_hours_start=existing.working_hours_start,
            working_hours_end=existing.working_hours_end,
            weekend_active=existing.weekend_active,
            created_at=existing.created_at,
            updated_at=existing.updated_at,
        )
    config = RouletteConfig(
        tenant_id=tenant_id,
        development_id=data.development_id,
        brokers=brokers_json,
        timeout_seconds=data.timeout_seconds,
        distribution_mode=DistributionModeEnum(data.distribution_mode.value),
        is_active=data.is_active,
        working_hours_start=data.working_hours_start,
        working_hours_end=data.working_hours_end,
        weekend_active=data.weekend_active,
        created_by=user.user_id,
    )
    db.add(config)
    await db.flush()
    await db.refresh(config)
    return RouletteConfigResponse(
        id=config.id,
        tenant_id=config.tenant_id,
        development_id=config.development_id,
        brokers=config.brokers,
        timeout_seconds=config.timeout_seconds,
        distribution_mode=config.distribution_mode.value,
        is_active=config.is_active,
        working_hours_start=config.working_hours_start,
        working_hours_end=config.working_hours_end,
        weekend_active=config.weekend_active,
        created_at=config.created_at,
        updated_at=config.updated_at,
    )


@router.get("/config/{development_id}", response_model=RouletteConfigResponse)
async def get_roulette_config(
    development_id: int,
    user: CurrentUser = Depends(require_permission("leads:read")),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(RouletteConfig).where(
            RouletteConfig.tenant_id == user.tenant_id,
            RouletteConfig.development_id == development_id,
            RouletteConfig.deleted_at.is_(None),
        )
    )
    config = result.scalar_one_or_none()
    if not config:
        raise HTTPException(404, detail="Configuração não encontrada")
    return RouletteConfigResponse(
        id=config.id,
        tenant_id=config.tenant_id,
        development_id=config.development_id,
        brokers=config.brokers,
        timeout_seconds=config.timeout_seconds,
        distribution_mode=config.distribution_mode.value,
        is_active=config.is_active,
        working_hours_start=config.working_hours_start,
        working_hours_end=config.working_hours_end,
        weekend_active=config.weekend_active,
        created_at=config.created_at,
        updated_at=config.updated_at,
    )


@router.get("/queue/{development_id}", response_model=QueueStatusResponse)
async def get_roulette_queue(
    development_id: int,
    user: CurrentUser = Depends(require_permission("leads:reassign")),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(RouletteConfig).where(
            RouletteConfig.tenant_id == user.tenant_id,
            RouletteConfig.development_id == development_id,
            RouletteConfig.deleted_at.is_(None),
        )
    )
    config = result.scalar_one_or_none()
    if not config:
        raise HTTPException(404, detail="Configuração não encontrada")
    now = datetime.now(timezone.utc)
    pending_result = await db.execute(
        select(RouletteAssignment, Lead)
        .join(Lead, Lead.id == RouletteAssignment.lead_id)
        .where(
            RouletteAssignment.tenant_id == user.tenant_id,
            RouletteAssignment.status == AssignmentStatusEnum.pending,
            Lead.development_interest_id == development_id,
            Lead.deleted_at.is_(None),
        )
    )
    pending = pending_result.all()
    items = []
    for row in pending:
        a, lead = row[0], row[1]
        sec = int((a.expires_at.replace(tzinfo=timezone.utc) - now).total_seconds()) if a.expires_at else 0
        items.append(
            PendingAssignmentItem(
                assignment_id=a.id,
                lead_id=a.lead_id,
                lead_name=lead.name,
                broker_name=_broker_display_name(a.user_id),
                assigned_at=a.assigned_at,
                expires_at=a.expires_at,
                seconds_remaining=max(0, sec),
                attempt_number=a.attempt_number,
            )
        )
    count_result = await db.execute(
        select(func.count(Lead.id)).where(
            Lead.tenant_id == user.tenant_id,
            Lead.development_interest_id == development_id,
            Lead.deleted_at.is_(None),
            Lead.stage == LeadStageEnum.new,
            Lead.owner_id.is_(None),
        )
    )
    leads_waiting = count_result.scalar() or 0
    next_broker = None
    if config.brokers:
        active = [b for b in config.brokers if isinstance(b, dict) and b.get("active")]
        if active:
            next_broker = NextBrokerInfo(
                user_id=active[0].get("user_id", 0),
                name=_broker_display_name(active[0].get("user_id", 0)),
                position_in_queue=1,
            )
    config_resp = RouletteConfigResponse(
        id=config.id,
        tenant_id=config.tenant_id,
        development_id=config.development_id,
        brokers=config.brokers,
        timeout_seconds=config.timeout_seconds,
        distribution_mode=config.distribution_mode.value,
        is_active=config.is_active,
        working_hours_start=config.working_hours_start,
        working_hours_end=config.working_hours_end,
        weekend_active=config.weekend_active,
        created_at=config.created_at,
        updated_at=config.updated_at,
    )
    return QueueStatusResponse(
        pending_assignments=items,
        next_broker=next_broker,
        leads_waiting=leads_waiting,
        config=config_resp,
    )


@router.get("/history", response_model=PaginatedAssignmentsResponse)
async def get_roulette_history(
    development_id: Optional[int] = Query(None),
    date_from: Optional[date] = Query(None),
    date_to: Optional[date] = Query(None),
    status: Optional[str] = Query(None),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    user: CurrentUser = Depends(require_permission("leads:reassign")),
    db: AsyncSession = Depends(get_db),
):
    q = select(RouletteAssignment).where(RouletteAssignment.tenant_id == user.tenant_id)
    if development_id is not None:
        q = q.where(
            RouletteAssignment.lead_id.in_(
                select(Lead.id).where(
                    Lead.tenant_id == user.tenant_id,
                    Lead.development_interest_id == development_id,
                    Lead.deleted_at.is_(None),
                )
            )
        )
    if date_from:
        q = q.where(RouletteAssignment.assigned_at >= datetime.combine(date_from, datetime.min.time()))
    if date_to:
        q = q.where(RouletteAssignment.assigned_at <= datetime.combine(date_to, datetime.max.time()))
    if status:
        q = q.where(RouletteAssignment.status == status)
    count_q = select(func.count()).select_from(q.subquery())
    total_result = await db.execute(count_q)
    total = total_result.scalar() or 0
    q = q.order_by(RouletteAssignment.assigned_at.desc()).offset((page - 1) * page_size).limit(page_size)
    rows_result = await db.execute(q)
    rows = rows_result.scalars().all()
    items = [
        AssignmentHistoryItem(
            id=a.id,
            lead_id=a.lead_id,
            user_id=a.user_id,
            status=a.status.value,
            assigned_at=a.assigned_at,
            responded_at=a.responded_at,
            attempt_number=a.attempt_number,
        )
        for a in rows
    ]
    pages = (total + page_size - 1) // page_size if page_size else 0
    return PaginatedAssignmentsResponse(
        items=items,
        total=total,
        page=page,
        page_size=page_size,
        pages=pages,
    )


@router.post("/brokers/heartbeat", status_code=204)
async def broker_heartbeat(
    user: CurrentUser = Depends(require_permission("leads:read")),
    db: AsyncSession = Depends(get_db),
):
    svc = RouletteService(db)
    await svc.update_broker_heartbeat(user.tenant_id, user.user_id)
    return None
