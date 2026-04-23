"""Router CRUD de propostas com workflow de aprovação."""
import logging
from datetime import datetime, timezone
from decimal import Decimal
from math import ceil

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.rbac import CurrentUser, require_permission
from app.models.development import Development
from app.models.lead import Lead
from app.models.proposal import Proposal, ProposalStatusEnum
from app.models.unit import Unit
from app.schemas.proposal import (
    PaginatedProposalsResponse,
    ProposalCreate,
    ProposalReject,
    ProposalResponse,
    ProposalSimulate,
    SimulationResponse,
)
from app.services.financial_validator import validate_proposal
from app.workers.inventory_tasks import (
    notify_admin_pending_approval,
    notify_broker_proposal_decision,
    notify_manager_pending_approval,
)

router = APIRouter(prefix="/proposals", tags=["proposals"])
logger = logging.getLogger(__name__)


async def _generate_numero_proposta(tenant_id: int, db: AsyncSession) -> str:
    year = datetime.now(timezone.utc).year
    count = await db.scalar(
        select(func.count()).select_from(Proposal).where(
            Proposal.tenant_id == tenant_id,
            Proposal.deleted_at.is_(None),
            func.extract("year", Proposal.created_at) == year,
        )
    )
    return f"PROP-{year}-{(int(count or 0) + 1):05d}"


async def _get_unit_for_tenant(unit_id: int, tenant_id: int, db: AsyncSession) -> Unit:
    result = await db.execute(
        select(Unit).where(
            Unit.id == unit_id,
            Unit.tenant_id == tenant_id,
            Unit.deleted_at.is_(None),
        )
    )
    unit = result.scalar_one_or_none()
    if not unit:
        raise HTTPException(status_code=404, detail="Unit not found")
    return unit


async def _get_development(
    development_id: int, tenant_id: int, db: AsyncSession
) -> Development:
    result = await db.execute(
        select(Development).where(
            Development.id == development_id,
            Development.tenant_id == tenant_id,
            Development.deleted_at.is_(None),
        )
    )
    dev = result.scalar_one_or_none()
    if not dev:
        raise HTTPException(status_code=404, detail="Development not found")
    return dev


async def _get_proposal_for_tenant(
    proposal_id: int, tenant_id: int, db: AsyncSession
) -> Proposal:
    result = await db.execute(
        select(Proposal).where(
            Proposal.id == proposal_id,
            Proposal.tenant_id == tenant_id,
            Proposal.deleted_at.is_(None),
        )
    )
    proposal = result.scalar_one_or_none()
    if not proposal:
        raise HTTPException(status_code=404, detail="Proposal not found")
    return proposal


async def _enrich_proposal_response(
    proposal: Proposal,
    unit: Unit,
    development: Development,
    db: AsyncSession,
) -> ProposalResponse:
    resp = ProposalResponse.model_validate(proposal)
    resp.unit_number = unit.unit_number
    resp.development_name = development.name
    resp.status = proposal.status.value if hasattr(proposal.status, "value") else str(proposal.status)
    resp.lead_name = None
    resp.broker_name = None
    lead_row = await db.get(Lead, proposal.lead_id)
    if lead_row is not None and lead_row.deleted_at is None:
        resp.lead_name = lead_row.name
    return resp


@router.post("/simulate", response_model=SimulationResponse)
async def simulate_proposal(
    body: ProposalSimulate,
    user: CurrentUser = Depends(require_permission("proposals:create")),
    db: AsyncSession = Depends(get_db),
):
    """Simula fluxo financeiro SEM salvar. Usado pela calculadora em tempo real."""
    unit = await _get_unit_for_tenant(body.unit_id, user.tenant_id, db)
    development = await _get_development(unit.development_id, user.tenant_id, db)

    balloon_dump = [b.model_dump() for b in body.balloon_schedule]
    user_can_approve = "proposals:approve" in user.permissions
    result = validate_proposal(
        unit=unit,
        development=development,
        entry_value=body.entry_value,
        entry_percent=body.entry_percent,
        monthly_installments=body.monthly_installments,
        monthly_value=body.monthly_value,
        balloon_schedule=balloon_dump,
        keys_value=body.keys_value,
        total_value=body.total_value,
        discount_percent=body.discount_percent,
        enforce_minimum_entry=not user_can_approve,
    )

    balloon_total = sum(Decimal(str(b.get("value", 0))) for b in balloon_dump)
    return SimulationResponse(
        is_valid=result.is_valid,
        requires_approval=result.requires_approval,
        requires_admin=result.requires_admin,
        errors=result.errors,
        total_computed=result.total_computed,
        summary={
            "unit_price": float(unit.current_price),
            "discount_value": float(unit.current_price * body.discount_percent / 100),
            "final_price": float(body.total_value),
            "entry_value": float(body.entry_value),
            "monthly_value": float(body.monthly_value),
            "monthly_installments": body.monthly_installments,
            "balloon_total": float(balloon_total),
            "keys_value": float(body.keys_value or 0),
        },
    )


@router.post("/", response_model=ProposalResponse, status_code=201)
async def create_proposal(
    body: ProposalCreate,
    user: CurrentUser = Depends(require_permission("proposals:create")),
    db: AsyncSession = Depends(get_db),
):
    """Cria proposta com validação financeira. Desconto acima do limite → pending_approval."""
    unit = await _get_unit_for_tenant(body.unit_id, user.tenant_id, db)
    development = await _get_development(unit.development_id, user.tenant_id, db)

    lead = await db.get(Lead, body.lead_id)
    if lead is None or lead.tenant_id != user.tenant_id or lead.deleted_at is not None:
        raise HTTPException(
            status_code=422,
            detail={
                "error": "lead_not_found",
                "message": "Lead não encontrado ou não pertence ao seu tenant",
            },
        )
    if "leads:reassign" not in user.permissions:
        if lead.owner_id is None or lead.owner_id != user.user_id:
            raise HTTPException(
                status_code=403,
                detail={
                    "error": "lead_not_owned",
                    "message": "Você só pode criar propostas para seus próprios leads",
                },
            )

    # Guard de estado da unidade: apenas disponível ou reservada (pelo próprio usuário).
    if unit.status not in ("available", "reserved"):
        raise HTTPException(
            status_code=422,
            detail={"error": "unit_status_invalid", "status": unit.status},
        )
    if (
        unit.status == "reserved"
        and getattr(unit, "reserved_by", None) is not None
        and unit.reserved_by != user.user_id
    ):
        has_override = (
            "inventory:release" in user.permissions
            or "inventory:manage_price" in user.permissions
        )
        if not has_override:
            raise HTTPException(
                status_code=422,
                detail={
                    "error": "unit_reserved_by_other_user",
                    "reserved_by": unit.reserved_by,
                },
            )

    balloon_dump = [b.model_dump() for b in body.balloon_schedule]
    user_can_approve = "proposals:approve" in user.permissions
    user_is_admin = "inventory:manage_price" in user.permissions
    validation = validate_proposal(
        unit=unit,
        development=development,
        entry_value=body.entry_value,
        entry_percent=body.entry_percent,
        monthly_installments=body.monthly_installments,
        monthly_value=body.monthly_value,
        balloon_schedule=balloon_dump,
        keys_value=body.keys_value,
        total_value=body.total_value,
        discount_percent=body.discount_percent,
        enforce_minimum_entry=not user_can_approve,
    )

    if not validation.is_valid:
        # UX: quando houver apenas 1 erro, retornamos um objeto ao invés de lista.
        if len(validation.errors) == 1:
            raise HTTPException(status_code=422, detail=validation.errors[0])
        raise HTTPException(status_code=422, detail=validation.errors)

    discount_value = unit.current_price * body.discount_percent / 100
    entry_below = body.entry_percent < development.min_entry_percent
    discount_above = body.discount_percent > development.max_discount_percent

    if user_is_admin:
        proposal_status = ProposalStatusEnum.draft
    elif user_can_approve:
        proposal_status = (
            ProposalStatusEnum.pending_approval
            if (entry_below or discount_above)
            else ProposalStatusEnum.draft
        )
    else:
        proposal_status = (
            ProposalStatusEnum.pending_approval
            if validation.requires_approval
            else ProposalStatusEnum.draft
        )

    proposal = Proposal(
        tenant_id=user.tenant_id,
        lead_id=body.lead_id,
        unit_id=body.unit_id,
        broker_id=user.user_id,
        entry_value=body.entry_value,
        entry_percent=body.entry_percent,
        monthly_installments=body.monthly_installments,
        monthly_value=body.monthly_value,
        balloon_schedule=balloon_dump,
        keys_value=body.keys_value,
        total_value=body.total_value,
        discount_value=discount_value,
        discount_percent=body.discount_percent,
        status=proposal_status,
        notes=body.notes,
        observacoes=body.observacoes or body.notes,
        validade_proposta=body.validade_proposta,
        forma_pagamento=body.forma_pagamento,
        banco_financiamento=body.banco_financiamento,
        numero_proposta=await _generate_numero_proposta(user.tenant_id, db),
        created_by=user.user_id,
    )
    db.add(proposal)
    await db.flush()

    if proposal_status == ProposalStatusEnum.pending_approval:
        lead_name = lead.name
        if user_can_approve and not user_is_admin:
            task = notify_admin_pending_approval.delay(
                proposal_id=proposal.id,
                tenant_id=user.tenant_id,
                unit_number=unit.unit_number,
                lead_name=lead_name,
                entry_percent=float(body.entry_percent),
                min_entry_percent=float(development.min_entry_percent),
                discount_percent=float(body.discount_percent),
                discount_value=float(discount_value),
            )
        else:
            task = notify_manager_pending_approval.delay(
                proposal_id=proposal.id,
                tenant_id=user.tenant_id,
                unit_number=unit.unit_number,
                lead_name=lead_name,
                discount_percent=float(body.discount_percent),
                discount_value=float(discount_value),
            )
        proposal.pending_approval_celery_task_id = task.id
        await db.flush()
        logger.info(
            "Proposal %s created with pending_approval. tenant=%s",
            proposal.id,
            user.tenant_id,
        )

    await db.commit()
    await db.refresh(proposal)
    return await _enrich_proposal_response(proposal, unit, development, db)


@router.get("/{proposal_id}", response_model=ProposalResponse)
async def get_proposal(
    proposal_id: int,
    user: CurrentUser = Depends(require_permission("proposals:read")),
    db: AsyncSession = Depends(get_db),
):
    proposal = await _get_proposal_for_tenant(proposal_id, user.tenant_id, db)
    unit = await _get_unit_for_tenant(proposal.unit_id, user.tenant_id, db)
    development = await _get_development(unit.development_id, user.tenant_id, db)
    return await _enrich_proposal_response(proposal, unit, development, db)


@router.get("/", response_model=PaginatedProposalsResponse)
async def list_proposals(
    status: str | None = None,
    search: str | None = None,
    development_id: int | None = None,
    broker_id: int | None = None,
    date_from: datetime | None = None,
    date_to: datetime | None = None,
    page: int = 1,
    page_size: int = 20,
    unit_id: int | None = None,
    lead_id: int | None = None,
    user: CurrentUser = Depends(require_permission("proposals:read")),
    db: AsyncSession = Depends(get_db),
):
    """Lista propostas do tenant (com paginação/filtros). Corretor vê apenas as próprias."""
    page = max(1, page)
    page_size = min(max(1, page_size), 100)
    query = select(Proposal).where(
        Proposal.tenant_id == user.tenant_id,
        Proposal.deleted_at.is_(None),
    )
    if "proposals:approve" not in user.permissions:
        query = query.where(Proposal.broker_id == user.user_id)
    if status:
        try:
            status_enum = ProposalStatusEnum(status)
            query = query.where(Proposal.status == status_enum)
        except ValueError:
            query = query.where(Proposal.status == status)
    else:
        query = query.where(Proposal.status != ProposalStatusEnum.cancelled)
    if broker_id is not None and "proposals:approve" in user.permissions:
        query = query.where(Proposal.broker_id == broker_id)
    if unit_id is not None:
        query = query.where(Proposal.unit_id == unit_id)
    if lead_id is not None:
        query = query.where(Proposal.lead_id == lead_id)
    if date_from is not None:
        query = query.where(Proposal.created_at >= date_from)
    if date_to is not None:
        query = query.where(Proposal.created_at <= date_to)
    if development_id is not None:
        query = query.join(Unit, Unit.id == Proposal.unit_id).where(Unit.development_id == development_id)
    if search:
        s = f"%{search}%"
        query = query.join(Lead, Lead.id == Proposal.lead_id).where(
            (Proposal.numero_proposta.ilike(s)) | (Lead.name.ilike(s))
        )

    total = int(await db.scalar(select(func.count()).select_from(query.subquery())) or 0)
    query = query.order_by(Proposal.created_at.desc()).offset((page - 1) * page_size).limit(page_size)
    result = await db.execute(query)
    proposals = result.scalars().all()

    items = []
    for p in proposals:
        unit = await _get_unit_for_tenant(p.unit_id, user.tenant_id, db)
        dev = await _get_development(unit.development_id, user.tenant_id, db)
        items.append(await _enrich_proposal_response(p, unit, dev, db))
    return PaginatedProposalsResponse(
        items=items,
        total=total,
        page=page,
        page_size=page_size,
        pages=ceil(total / page_size) if page_size else 0,
    )


@router.post("/{proposal_id}/approve", response_model=ProposalResponse)
async def approve_proposal(
    proposal_id: int,
    user: CurrentUser = Depends(require_permission("proposals:approve")),
    db: AsyncSession = Depends(get_db),
):
    """Aprova proposta. Apenas gerente ou admin."""
    proposal = await _get_proposal_for_tenant(proposal_id, user.tenant_id, db)
    unit = await _get_unit_for_tenant(proposal.unit_id, user.tenant_id, db)
    development = await _get_development(unit.development_id, user.tenant_id, db)

    if proposal.status != ProposalStatusEnum.pending_approval:
        raise HTTPException(
            status_code=422,
            detail={"error": "proposal_not_pending", "current_status": proposal.status.value},
        )

    proposal.status = ProposalStatusEnum.approved
    proposal.approved_by = user.user_id
    proposal.approved_at = datetime.now(timezone.utc)
    proposal.aprovado_por = user.user_id
    proposal.aprovado_em = proposal.approved_at
    proposal.updated_by = user.user_id
    await db.commit()
    await db.refresh(proposal)

    notify_broker_proposal_decision.delay(
        proposal_id=proposal.id,
        broker_user_id=proposal.broker_id,
        tenant_id=user.tenant_id,
        decision="approved",
        unit_number=unit.unit_number,
        rejection_reason=None,
    )
    logger.info("Proposal %s approved by user %s", proposal_id, user.user_id)
    return await _enrich_proposal_response(proposal, unit, development, db)


@router.post("/{proposal_id}/reject", response_model=ProposalResponse)
async def reject_proposal(
    proposal_id: int,
    body: ProposalReject,
    user: CurrentUser = Depends(require_permission("proposals:reject")),
    db: AsyncSession = Depends(get_db),
):
    """Rejeita proposta. Motivo obrigatório."""
    proposal = await _get_proposal_for_tenant(proposal_id, user.tenant_id, db)
    unit = await _get_unit_for_tenant(proposal.unit_id, user.tenant_id, db)
    development = await _get_development(unit.development_id, user.tenant_id, db)

    if proposal.status not in (ProposalStatusEnum.pending_approval, ProposalStatusEnum.draft):
        raise HTTPException(
            status_code=422,
            detail={"error": "proposal_not_rejectable", "current_status": proposal.status.value},
        )

    proposal.status = ProposalStatusEnum.rejected
    proposal.rejection_reason = body.rejection_reason
    proposal.motivo_rejeicao = body.rejection_reason
    proposal.rejeitado_por = user.user_id
    proposal.rejeitado_em = datetime.now(timezone.utc)
    proposal.approved_by = user.user_id
    proposal.approved_at = datetime.now(timezone.utc)
    proposal.updated_by = user.user_id
    await db.commit()
    await db.refresh(proposal)

    notify_broker_proposal_decision.delay(
        proposal_id=proposal.id,
        broker_user_id=proposal.broker_id,
        tenant_id=user.tenant_id,
        decision="rejected",
        unit_number=unit.unit_number,
        rejection_reason=body.rejection_reason,
    )
    return await _enrich_proposal_response(proposal, unit, development, db)


@router.post("/{proposal_id}/cancel", response_model=ProposalResponse)
async def cancel_proposal(
    proposal_id: int,
    user: CurrentUser = Depends(require_permission("proposals:create")),
    db: AsyncSession = Depends(get_db),
):
    proposal = await _get_proposal_for_tenant(proposal_id, user.tenant_id, db)
    if proposal.status not in (ProposalStatusEnum.draft, ProposalStatusEnum.pending_approval):
        raise HTTPException(status_code=422, detail="Somente proposta rascunho/pendente pode ser cancelada")
    if proposal.broker_id != user.user_id and "proposals:approve" not in (user.permissions or []):
        raise HTTPException(status_code=403, detail="Sem permissão")
    proposal.status = ProposalStatusEnum.cancelled
    proposal.updated_by = user.user_id
    await db.commit()
    await db.refresh(proposal)
    unit = await _get_unit_for_tenant(proposal.unit_id, user.tenant_id, db)
    dev = await _get_development(unit.development_id, user.tenant_id, db)
    return await _enrich_proposal_response(proposal, unit, dev, db)


@router.post("/{proposal_id}/pdf")
async def generate_proposal_pdf(
    proposal_id: int,
    user: CurrentUser = Depends(require_permission("proposals:read")),
    db: AsyncSession = Depends(get_db),
):
    proposal = await _get_proposal_for_tenant(proposal_id, user.tenant_id, db)
    proposal.pdf_url = f"https://mock.local/proposals/{proposal_id}/pdf"
    proposal.updated_by = user.user_id
    await db.commit()
    return {"pdf_url": proposal.pdf_url}
