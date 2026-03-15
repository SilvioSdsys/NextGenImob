"""LeadService: lógica de negócio e RBAC para leads (AsyncSession)."""
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Optional

from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.lead import Lead, LeadStageEnum, LeadSourceEnum
from app.models.lead_interaction import LeadInteraction, InteractionTypeEnum
from app.schemas.lead import (
    LeadCreate,
    LeadUpdate,
    LeadResponse,
    LeadDetailResponse,
    LeadRevealResponse,
    LeadInteractionResponse,
    PaginatedLeadsResponse,
    _mask_email,
    _mask_phone,
    LeadStage,
    LeadSource,
    ScoreLabel,
)
from app.core.rbac import CurrentUser
from app.core.database import get_tenant_id
from app.core.audit import audit_log


@dataclass
class LeadFilters:
    stage: Optional[list[str]] = None  # lista: filtra stage IN (...)
    source: Optional[list[str]] = None
    owner_id: Optional[int] = None
    development_id: Optional[int] = None
    score_label: Optional[list[str]] = None
    tags: Optional[list[str]] = None
    date_from: Optional[datetime] = None
    date_to: Optional[datetime] = None
    search: Optional[str] = None
    order_by: str = "created_at"
    order_dir: str = "desc"


def _apply_rbac_filter(query, user: CurrentUser):
    """Aplica filtro de visibilidade por role: corretor/broker só vê seus leads; admin/gerente vê todos."""
    tenant_id = get_tenant_id() or user.tenant_id
    query = query.where(Lead.tenant_id == tenant_id, Lead.deleted_at.is_(None))
    if user.role in ("corretor", "broker"):
        query = query.where(Lead.owner_id == user.user_id)
    return query


def _safe_score_label(lead: Lead) -> Optional[ScoreLabel]:
    """Converte score_label do modelo para o schema; modelo pode ter 'urgent', schema só cold/warm/hot."""
    if not lead.score_label or not hasattr(lead.score_label, "value"):
        return None
    val = lead.score_label.value
    try:
        return ScoreLabel(val)
    except ValueError:
        return ScoreLabel.hot if val == "urgent" else None


def _safe_source(lead: Lead) -> LeadSource:
    """Converte source do modelo para o schema; modelo pode ter google/portal_* etc., schema não."""
    if not hasattr(lead.source, "value"):
        return LeadSource.outro
    try:
        return LeadSource(lead.source.value)
    except ValueError:
        return LeadSource.outro


def _safe_stage(lead: Lead) -> LeadStage:
    """Converte stage do modelo para o schema; modelo pode ter 'visiting', schema não."""
    if not hasattr(lead.stage, "value"):
        return LeadStage.new
    val = lead.stage.value
    try:
        return LeadStage(val)
    except ValueError:
        return LeadStage.visit_scheduled if val == "visiting" else LeadStage.new


def _lead_to_response(lead: Lead, email_masked: Optional[str] = None, phone_masked: Optional[str] = None) -> LeadResponse:
    return LeadResponse(
        id=lead.id,
        name=lead.name,
        email_masked=email_masked,
        phone_masked=phone_masked,
        source=_safe_source(lead),
        stage=_safe_stage(lead),
        owner_id=lead.owner_id,
        development_id=lead.development_interest_id,
        score=lead.score,
        score_label=_safe_score_label(lead),
        tags=lead.tags or [],
        fgts=lead.fgts or False,
        investor=lead.investor or False,
        last_contact_at=lead.last_contact_at,
        created_at=lead.created_at,
    )


class LeadService:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def list_leads(
        self,
        user: CurrentUser,
        filters: LeadFilters,
        page: int = 1,
        page_size: int = 20,
    ) -> PaginatedLeadsResponse:
        page_size = min(page_size, 100)
        page = max(1, page)
        q = select(Lead)
        q = _apply_rbac_filter(q, user)
        if filters.stage:
            q = q.where(Lead.stage.in_(filters.stage))
        if filters.source:
            q = q.where(Lead.source.in_(filters.source))
        if filters.owner_id is not None:
            q = q.where(Lead.owner_id == filters.owner_id)
        if filters.development_id is not None:
            q = q.where(Lead.development_interest_id == filters.development_id)
        if filters.score_label:
            q = q.where(Lead.score_label.in_(filters.score_label))
        if filters.date_from:
            q = q.where(Lead.created_at >= filters.date_from)
        if filters.date_to:
            q = q.where(Lead.created_at <= filters.date_to)
        if filters.search:
            q = q.where(Lead.name.ilike(f"%{filters.search}%"))
        count_q = select(func.count()).select_from(q.subquery())
        total_result = await self.db.execute(count_q)
        total = total_result.scalar() or 0
        order_col = getattr(Lead, filters.order_by, Lead.created_at)
        if filters.order_dir == "desc":
            q = q.order_by(order_col.desc())
        else:
            q = q.order_by(order_col.asc())
        q = q.offset((page - 1) * page_size).limit(page_size)
        result = await self.db.execute(q)
        rows = result.scalars().all()
        items = [_lead_to_response(lead, _mask_email(None), _mask_phone(None)) for lead in rows]
        pages = (total + page_size - 1) // page_size if page_size else 0
        return PaginatedLeadsResponse(
            items=items,
            total=total,
            page=page,
            page_size=page_size,
            pages=pages,
        )

    async def get_lead(self, lead_id: int, user: CurrentUser) -> Optional[LeadDetailResponse]:
        q = select(Lead).where(Lead.id == lead_id)
        q = _apply_rbac_filter(q, user)
        result = await self.db.execute(q)
        lead = result.scalar_one_or_none()
        if not lead:
            return None
        iq = select(LeadInteraction).where(LeadInteraction.lead_id == lead_id).order_by(LeadInteraction.created_at.desc())
        i_result = await self.db.execute(iq)
        interactions = i_result.scalars().all()
        interactions_resp = [
            LeadInteractionResponse(
                id=i.id,
                lead_id=i.lead_id,
                user_id=i.user_id,
                type=i.channel.value if hasattr(i.channel, "value") else str(i.channel),
                body=i.content,
                audio_url=i.audio_url,
                transcription_status=i.transcription_status.value if i.transcription_status else None,
                transcription_text=i.transcription_text,
                metadata=i.extra_metadata,
                created_at=i.created_at,
            )
            for i in interactions
        ]
        return LeadDetailResponse(
            **_lead_to_response(lead).model_dump(),
            notes=lead.notes,
            utm_source=lead.utm_source,
            utm_medium=lead.utm_medium,
            utm_campaign=lead.utm_campaign,
            interactions=interactions_resp,
        )

    async def create_lead(self, data: LeadCreate, user: CurrentUser) -> LeadResponse:
        tenant_id = get_tenant_id() or user.tenant_id
        try:
            source_enum = LeadSourceEnum(data.source.value)
        except ValueError:
            source_enum = LeadSourceEnum.manual
        lead = Lead(
            tenant_id=tenant_id,
            name=data.name,
            email_encrypted=data.email,
            phone_encrypted=data.phone,
            source=source_enum,
            development_interest_id=data.development_id,
            stage=LeadStageEnum.new,
            tags=data.tags,
            fgts=data.fgts,
            investor=data.investor,
            notes=data.notes,
            utm_source=data.utm_source,
            utm_medium=data.utm_medium,
            utm_campaign=data.utm_campaign,
            created_by=user.user_id,
        )
        self.db.add(lead)
        await self.db.flush()
        await self.db.refresh(lead)
        return _lead_to_response(lead, _mask_email(data.email), _mask_phone(data.phone))

    async def update_lead(self, lead_id: int, data: LeadUpdate, user: CurrentUser) -> Optional[LeadResponse]:
        q = select(Lead).where(Lead.id == lead_id)
        q = _apply_rbac_filter(q, user)
        result = await self.db.execute(q)
        lead = result.scalar_one_or_none()
        if not lead:
            return None
        if user.role in ("corretor", "broker") and lead.owner_id != user.user_id:
            return None
        if data.name is not None:
            lead.name = data.name
        if data.tags is not None:
            lead.tags = data.tags
        if data.fgts is not None:
            lead.fgts = data.fgts
        if data.investor is not None:
            lead.investor = data.investor
        if data.notes is not None:
            lead.notes = data.notes
        lead.updated_by = user.user_id
        await self.db.flush()
        await self.db.refresh(lead)
        return _lead_to_response(lead)

    async def change_stage(self, lead_id: int, new_stage: LeadStage, user: CurrentUser) -> Optional[LeadResponse]:
        q = select(Lead).where(Lead.id == lead_id)
        q = _apply_rbac_filter(q, user)
        result = await self.db.execute(q)
        lead = result.scalar_one_or_none()
        if not lead:
            return None
        if lead.stage == LeadStageEnum.won:
            return None
        old_stage = lead.stage
        lead.stage = LeadStageEnum(new_stage.value)
        lead.updated_by = user.user_id
        interaction = LeadInteraction(
            tenant_id=lead.tenant_id,
            lead_id=lead.id,
            user_id=user.user_id,
            channel=InteractionTypeEnum.stage_change,
            content=f"Stage: {old_stage.value} → {new_stage.value}",
            extra_metadata={"from": old_stage.value, "to": new_stage.value},
        )
        self.db.add(interaction)
        await self.db.flush()
        await self.db.refresh(lead)
        return _lead_to_response(lead)

    async def soft_delete(self, lead_id: int, user: CurrentUser) -> bool:
        q = select(Lead).where(Lead.id == lead_id)
        q = _apply_rbac_filter(q, user)
        result = await self.db.execute(q)
        lead = result.scalar_one_or_none()
        if not lead:
            return False
        if lead.stage == LeadStageEnum.won:
            return False
        lead.deleted_at = datetime.now(timezone.utc)
        lead.updated_by = user.user_id
        await self.db.flush()
        return True

    async def reveal_contact(
        self,
        lead_id: int,
        user: CurrentUser,
        request_ip: str,
        request_user_agent: str,
    ) -> Optional[LeadRevealResponse]:
        q = select(Lead).where(Lead.id == lead_id)
        q = _apply_rbac_filter(q, user)
        result = await self.db.execute(q)
        lead = result.scalar_one_or_none()
        if not lead:
            return None
        revealed_at = datetime.now(timezone.utc)
        expires_at = datetime.fromtimestamp(revealed_at.timestamp() + 30, tz=timezone.utc)
        email_plain = lead.email_encrypted  # decrypt if stored encrypted
        phone_plain = lead.phone_encrypted
        try:
            from app.core.encryption import decrypt_value
            if lead.email_encrypted:
                email_plain = decrypt_value(lead.email_encrypted)
            if lead.phone_encrypted:
                phone_plain = decrypt_value(lead.phone_encrypted)
        except Exception:
            pass
        await audit_log(
            action="reveal_contact",
            tenant_id=user.tenant_id,
            user_id=user.user_id,
            lead_id=lead_id,
            result="success",
            ip_address=request_ip,
            user_agent=request_user_agent,
            extra={"fields_revealed": ["phone" if phone_plain else None, "email" if email_plain else None]},
            db=self.db,
        )
        return LeadRevealResponse(
            lead_id=lead.id,
            email=email_plain,
            phone=phone_plain,
            revealed_at=revealed_at,
            expires_at=expires_at,
        )

    async def reassign_lead(self, lead_id: int, new_owner_id: int, user: CurrentUser) -> Optional[LeadResponse]:
        if "leads:reassign" not in user.permissions and user.role not in ("gerente", "admin", "super_admin"):
            return None
        q = select(Lead).where(Lead.id == lead_id)
        q = _apply_rbac_filter(q, user)
        result = await self.db.execute(q)
        lead = result.scalar_one_or_none()
        if not lead:
            return None
        lead.owner_id = new_owner_id
        lead.updated_by = user.user_id
        interaction = LeadInteraction(
            tenant_id=lead.tenant_id,
            lead_id=lead.id,
            user_id=user.user_id,
            channel=InteractionTypeEnum.system,
            content=f"Lead reatribuído para user_id={new_owner_id}",
        )
        self.db.add(interaction)
        await self.db.flush()
        await self.db.refresh(lead)
        return _lead_to_response(lead)


def get_lead_service(db: AsyncSession) -> LeadService:
    return LeadService(db)
