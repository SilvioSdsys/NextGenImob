"""Router FastAPI para leads — thin layer, lógica no LeadService."""
from typing import List, Optional

from fastapi import APIRouter, Depends, Request, HTTPException, Query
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
)
from app.services.lead_service import LeadService, LeadFilters, get_lead_service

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
    return await service.list_leads(user, filters, page=page, page_size=page_size)


@router.post("/", response_model=LeadResponse, status_code=201)
async def create_lead(
    data: LeadCreate,
    user: CurrentUser = Depends(require_permission("leads:create")),
    db: AsyncSession = Depends(get_db),
):
    service = get_lead_service(db)
    return await service.create_lead(data, user)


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
