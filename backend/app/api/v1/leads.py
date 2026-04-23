"""Router FastAPI para leads — thin layer, lógica no LeadService."""

# TODO: Vol. 6, Seção 3.4 — slowapi para rate limiting em endpoints públicos relacionados a leads
# (ex.: POST /leads/webhook/{development_id} está em webhook.py: 100 req/min por development_id).
# pip install slowapi

from typing import List, Optional

from fastapi import APIRouter, Depends, Request, HTTPException, Query, UploadFile, File
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.rbac import CurrentUser, get_db, require_permission
from app.schemas.lead import (
    LeadCreate,
    LeadUpdate,
    LeadResponse,
    LeadDetailResponse,
    LeadRevealResponse,
    LeadInteractionResponse,
    PaginatedLeadsResponse,
    LeadStage,
    ChangeStageBody,
    InteractionCreate,
    AudioUploadResponse,
    TranscriptionStatusResponse,
)
from app.services.lead_service import LeadService, LeadFilters, get_lead_service
from sqlalchemy import select, update as sa_update
from app.models.lead_interaction import LeadInteraction
from app.models.lead import Lead
from app.models.billing import TenantSubscription
from app.models.visit import Visit
from app.schemas.visit import VisitResponse, visit_to_response
from app.middleware.feature_access import require_feature, require_quota, require_write_access
from app.core.redis_client import get_redis
from app.services.billing_service import invalidate_subscription_cache

router = APIRouter(prefix="/leads", tags=["leads"])


def _norm_list(v: Optional[List[str]] | Optional[str]) -> Optional[List[str]]:
    """Normaliza query param: string vira lista de 1 item; lista vazia vira None."""
    if v is None:
        return None
    if isinstance(v, str):
        return [v] if v.strip() else None
    return [x for x in v if x and str(x).strip()] or None


@router.get("/", response_model=PaginatedLeadsResponse)
async def list_leads(
    request: Request,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    stage: Optional[List[str]] = Query(None),
    source: Optional[List[str]] = Query(None),
    owner_id: Optional[int] = Query(None),
    development_id: Optional[int] = Query(None),
    score_label: Optional[List[str]] = Query(None),
    search: Optional[str] = Query(None),
    order_by: str = Query("created_at"),
    order_dir: str = Query("desc"),
    user: CurrentUser = Depends(require_permission("leads:read")),
    db: AsyncSession = Depends(get_db),
):
    service = get_lead_service(db)
    filters = LeadFilters(
        stage=_norm_list(stage),
        source=_norm_list(source),
        owner_id=owner_id,
        development_id=development_id,
        score_label=_norm_list(score_label),
        search=search,
        order_by=order_by,
        order_dir=order_dir,
    )
    auth_header = request.headers.get("authorization", "")
    token = auth_header.removeprefix("Bearer ").strip() if auth_header else None
    return await service.list_leads(user, filters, page=page, page_size=page_size, auth_token=token)


@router.post("/", response_model=LeadResponse, status_code=201)
async def create_lead(
    data: LeadCreate,
    user: CurrentUser = Depends(require_permission("leads:create")),
    db: AsyncSession = Depends(get_db),
    _: None = Depends(require_feature("lead_engine")),
    _quota: None = Depends(require_quota("leads", increment=1)),
    __: None = Depends(require_write_access()),
):
    service = get_lead_service(db)
    created = await service.create_lead(data, user)

    # Incrementa contador mensal após criação bem-sucedida.
    await db.execute(
        sa_update(TenantSubscription)
        .where(TenantSubscription.tenant_id == user.tenant_id)
        .values(leads_used_current_month=TenantSubscription.leads_used_current_month + 1)
    )
    # commit será feito no final do request por get_db

    # best-effort: invalida cache
    try:
        redis = await get_redis()
        await invalidate_subscription_cache(user.tenant_id, redis)
    except Exception:
        pass

    return created


@router.get("/{lead_id}", response_model=LeadDetailResponse)
async def get_lead(
    lead_id: int,
    user: CurrentUser = Depends(require_permission("leads:read")),
    db: AsyncSession = Depends(get_db),
):
    service = get_lead_service(db)
    result = await service.get_lead(lead_id, user)
    if result is None:
        raise HTTPException(404, detail="Lead não encontrado")
    return result


@router.patch("/{lead_id}/stage", response_model=LeadResponse)
async def change_stage(
    lead_id: int,
    body: ChangeStageBody,
    user: CurrentUser = Depends(require_permission("leads:update")),
    db: AsyncSession = Depends(get_db),
    _: None = Depends(require_write_access()),
):
    service = get_lead_service(db)
    result = await service.change_stage(lead_id, body.new_stage, user)
    if result is None:
        raise HTTPException(404, detail="Lead não encontrado ou stage inválido")
    return result


@router.patch("/{lead_id}", response_model=LeadResponse)
async def update_lead(
    lead_id: int,
    data: LeadUpdate,
    user: CurrentUser = Depends(require_permission("leads:update")),
    db: AsyncSession = Depends(get_db),
    _: None = Depends(require_write_access()),
):
    service = get_lead_service(db)
    result = await service.update_lead(lead_id, data, user)
    if result is None:
        raise HTTPException(404, detail="Lead não encontrado ou sem permissão")
    return result


@router.delete("/{lead_id}", status_code=204)
async def delete_lead(
    lead_id: int,
    user: CurrentUser = Depends(require_permission("leads:delete")),
    db: AsyncSession = Depends(get_db),
    _: None = Depends(require_write_access()),
):
    service = get_lead_service(db)
    if not await service.soft_delete(lead_id, user):
        raise HTTPException(404, detail="Lead não encontrado ou não pode ser excluído (won)")
    return None


@router.patch("/{lead_id}/reveal-contact", response_model=LeadRevealResponse)
async def reveal_contact(
    lead_id: int,
    request: Request,
    user: CurrentUser = Depends(require_permission("leads:read")),
    db: AsyncSession = Depends(get_db),
):
    service = get_lead_service(db)
    ip = request.client.host if request.client else "unknown"
    ua = request.headers.get("user-agent", "unknown")
    result = await service.reveal_contact(lead_id, user, ip, ua)
    if result is None:
        raise HTTPException(404, detail="Lead não encontrado")
    return result


@router.post("/{lead_id}/reassign", response_model=LeadResponse)
async def reassign_lead(
    lead_id: int,
    new_owner_id: int = Query(..., description="user_id do novo responsável"),
    user: CurrentUser = Depends(require_permission("leads:reassign")),
    db: AsyncSession = Depends(get_db),
):
    service = get_lead_service(db)
    result = await service.reassign_lead(lead_id, new_owner_id, user)
    if result is None:
        raise HTTPException(404, detail="Lead não encontrado ou sem permissão")
    return result


@router.post(
    "/{lead_id}/interactions/audio",
    status_code=202,
    response_model=AudioUploadResponse,
    summary="Upload de nota de voz",
)
async def upload_audio_interaction(
    lead_id: int,
    audio: UploadFile = File(...),
    user: CurrentUser = Depends(require_permission("leads:update")),
    db: AsyncSession = Depends(get_db),
):
    ALLOWED_AUDIO_TYPES = {
        "audio/webm",
        "audio/mpeg",
        "audio/mp4",
        "audio/ogg",
        "audio/m4a",
        "audio/x-m4a",
        "audio/wav",
    }
    ct = (audio.content_type or "").split(";")[0].strip().lower()
    if ct not in ALLOWED_AUDIO_TYPES:
        raise HTTPException(
            status_code=422,
            detail={"error": "invalid_audio_format", "allowed": list(ALLOWED_AUDIO_TYPES)},
        )
    MAX_SIZE = 25 * 1024 * 1024
    contents = await audio.read()
    if len(contents) > MAX_SIZE:
        raise HTTPException(
            status_code=422,
            detail={
                "error": "audio_too_large",
                "max_mb": 25,
                "received_mb": round(len(contents) / 1024 / 1024, 1),
            },
        )
    service = get_lead_service(db)
    interaction = await service.create_audio_interaction(
        lead_id=lead_id,
        audio_contents=contents,
        audio_content_type=ct,
        audio_filename=audio.filename or "audio",
        user=user,
    )
    from app.workers.transcription_tasks import transcribe_audio

    transcribe_audio.delay(interaction.id)
    return AudioUploadResponse(interaction_id=interaction.id, status="processing")


@router.get(
    "/{lead_id}/interactions/{interaction_id}/transcription",
    response_model=TranscriptionStatusResponse,
    summary="Status da transcrição de nota de voz",
)
async def get_transcription_status(
    lead_id: int,
    interaction_id: int,
    user: CurrentUser = Depends(require_permission("leads:read")),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(LeadInteraction)
        .join(Lead, Lead.id == LeadInteraction.lead_id)
        .where(
            LeadInteraction.id == interaction_id,
            LeadInteraction.lead_id == lead_id,
            Lead.tenant_id == user.tenant_id,
            Lead.deleted_at.is_(None),
        )
    )
    interaction = result.scalar_one_or_none()
    if not interaction:
        raise HTTPException(status_code=404, detail="Interaction não encontrada")
    st = interaction.transcription_status.value if interaction.transcription_status else None
    if st == "done":
        st = "completed"
    return TranscriptionStatusResponse(
        interaction_id=interaction_id,
        transcription_status=st,
        transcription_text=interaction.transcription_text,
    )


@router.get("/{lead_id}/interactions", response_model=list[LeadInteractionResponse])
async def list_interactions(
    lead_id: int,
    user: CurrentUser = Depends(require_permission("leads:read")),
    db: AsyncSession = Depends(get_db),
):
    detail = await get_lead_service(db).get_lead(lead_id, user)
    if detail is None:
        raise HTTPException(404, detail="Lead não encontrado")
    return detail.interactions


@router.post("/{lead_id}/interactions", response_model=LeadInteractionResponse, status_code=201)
async def create_interaction(
    lead_id: int,
    data: InteractionCreate,
    user: CurrentUser = Depends(require_permission("leads:update")),
    db: AsyncSession = Depends(get_db),
):
    from app.models.lead_interaction import LeadInteraction
    from app.core.database import get_tenant_id

    service = get_lead_service(db)
    lead = await service.get_lead(lead_id, user)
    if lead is None:
        raise HTTPException(404, detail="Lead não encontrado")
    tenant_id = get_tenant_id() or user.tenant_id
    try:
        from app.models.lead_interaction import InteractionTypeEnum
        itype = InteractionTypeEnum(data.type)
    except ValueError:
        itype = InteractionTypeEnum.note
    interaction = LeadInteraction(
        tenant_id=tenant_id,
        lead_id=lead_id,
        user_id=user.user_id,
        channel=itype,
        content=data.body,
        extra_metadata=data.metadata,
    )
    db.add(interaction)
    await db.flush()
    await db.refresh(interaction)
    try:
        from app.workers.ai_tasks import schedule_analyze_sentiment, schedule_audit_attendance, schedule_score_lead

        schedule_score_lead(lead_id, tenant_id, countdown=60)
        if itype not in (InteractionTypeEnum.system, InteractionTypeEnum.stage_change):
            schedule_analyze_sentiment(int(interaction.id), int(tenant_id), countdown=5)
        body = data.body or ""
        if itype == InteractionTypeEnum.note and len(body) > 100:
            schedule_audit_attendance(int(interaction.id), int(tenant_id), int(user.user_id), countdown=10)
        if itype == InteractionTypeEnum.audio_note and len(body) > 100:
            schedule_audit_attendance(int(interaction.id), int(tenant_id), int(user.user_id), countdown=10)
    except Exception:
        pass
    return LeadInteractionResponse(
        id=interaction.id,
        lead_id=interaction.lead_id,
        user_id=interaction.user_id,
        type=interaction.channel.value,
        body=interaction.content,
        audio_url=interaction.audio_url,
        transcription_status=interaction.transcription_status.value if interaction.transcription_status else None,
        transcription_text=interaction.transcription_text,
        metadata=interaction.extra_metadata,
        created_at=interaction.created_at,
    )


@router.get("/{lead_id}/visits", response_model=list[VisitResponse])
async def list_lead_visits(
    lead_id: int,
    user: CurrentUser = Depends(require_permission("leads:read")),
    db: AsyncSession = Depends(get_db),
):
    query = (
        select(Visit)
        .where(
            Visit.lead_id == lead_id,
            Visit.tenant_id == user.tenant_id,
            Visit.deleted_at.is_(None),
        )
        .order_by(Visit.data_visita.asc())
    )
    role = (user.role or "").lower()
    can_view_all = role in ("admin", "super_admin", "manager", "gerente") or "leads:reassign" in (user.permissions or [])
    if not can_view_all:
        query = query.where(Visit.owner_id == user.user_id)
    rows = await db.execute(query)
    items = rows.scalars().all()
    return [visit_to_response(v) for v in items]
