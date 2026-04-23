"""LeadService: lógica de negócio e RBAC para leads (AsyncSession)."""
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone
from hashlib import sha1
from time import monotonic
from typing import Optional

import httpx
from fastapi import HTTPException
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.models.ai import SentimentAlert
from app.models.lead import Lead, LeadStageEnum, LeadSourceEnum
from app.models.lead_interaction import LeadInteraction, InteractionTypeEnum, TranscriptionStatusEnum
from app.services.storage_service import upload_bytes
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

_OWNER_MAP_CACHE_TTL_SECONDS = 60.0
_owner_map_cache: dict[tuple[int, str], tuple[float, dict[int, str]]] = {}


def _normalize_gam_users_url() -> str:
    raw = (settings.GAMCONVERSAO_URL or "").strip().rstrip("/")
    if not raw:
        raw = "http://localhost:8001"
    if raw.endswith("/api/v1"):
        return f"{raw}/users"
    return f"{raw}/api/v1/users"


async def _fetch_owner_name_map(tenant_id: int, token: str | None) -> dict[int, str]:
    """Busca nomes de usuários no GamConversao com cache best-effort (TTL 60s)."""
    if not token:
        return {}
    token_hash = sha1(token.encode("utf-8")).hexdigest()[:16]
    cache_key = (tenant_id, token_hash)
    now = monotonic()
    cached = _owner_map_cache.get(cache_key)
    if cached and cached[0] > now:
        return cached[1]

    user_map: dict[int, str] = {}
    try:
        async with httpx.AsyncClient(timeout=3.0) as client:
            res = await client.get(
                _normalize_gam_users_url(),
                headers={"Authorization": f"Bearer {token}"},
                params={"page_size": 500},
            )
        if res.status_code == 200:
            payload = res.json()
            users = payload.get("items", []) if isinstance(payload, dict) else payload
            if isinstance(users, list):
                for u in users:
                    if not isinstance(u, dict):
                        continue
                    uid = u.get("id")
                    name = (u.get("full_name") or u.get("name") or "").strip()
                    if isinstance(uid, int) and name:
                        user_map[uid] = name
    except Exception:
        # Falha em serviço externo nunca pode quebrar listagem de leads.
        user_map = {}

    _owner_map_cache[cache_key] = (now + _OWNER_MAP_CACHE_TTL_SECONDS, user_map)
    return user_map


def _normalize_role(user: CurrentUser) -> str:
    """Role em minúsculas para comparação estável (JWT pode variar em caixa ou formato)."""
    r = (user.role or "").strip().lower()
    return r if r else "corretor"


def _apply_lead_visibility_rbac(query, user: CurrentUser):
    """
    Visibilidade de leads por papel (sempre no service):
    - broker / corretor: apenas leads onde owner_id == user.user_id
    - manager / gerente: todo o tenant (sem modelo User no MVP; equipe futura)
    - admin / super_admin: todo o tenant
    """
    tenant_id = get_tenant_id() or user.tenant_id
    query = query.where(Lead.tenant_id == tenant_id, Lead.deleted_at.is_(None))
    role = _normalize_role(user)
    if role in ("corretor", "broker"):
        query = query.where(Lead.owner_id == user.user_id)
    return query


def _may_use_owner_id_query_param(user: CurrentUser) -> bool:
    """Corretor nunca pode filtrar por outro owner_id (nem sobrescrever o RBAC)."""
    role = _normalize_role(user)
    if role in ("corretor", "broker"):
        return False
    if role in ("admin", "super_admin", "manager", "gerente"):
        return True
    return "leads:reassign" in (user.permissions or [])


# Alias legado usado em vários métodos
_apply_rbac_filter = _apply_lead_visibility_rbac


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
    """Converte stage do modelo para o schema."""
    if not hasattr(lead.stage, "value"):
        return LeadStage.new
    val = lead.stage.value
    try:
        return LeadStage(val)
    except ValueError:
        return LeadStage.new


def _lead_to_response(
    lead: Lead,
    email_masked: Optional[str] = None,
    phone_masked: Optional[str] = None,
    *,
    latest_sentiment: Optional[str] = None,
    owner_name: Optional[str] = None,
) -> LeadResponse:
    return LeadResponse(
        id=lead.id,
        name=lead.name,
        email_masked=email_masked,
        phone_masked=phone_masked,
        source=_safe_source(lead),
        stage=_safe_stage(lead),
        owner_id=lead.owner_id,
        owner_name=owner_name,
        development_id=lead.development_interest_id,
        score=lead.score,
        score_label=_safe_score_label(lead),
        tags=lead.tags or [],
        fgts=lead.fgts or False,
        investor=lead.investor or False,
        last_contact_at=lead.last_contact_at,
        created_at=lead.created_at,
        latest_sentiment=latest_sentiment,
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
        auth_token: str | None = None,
    ) -> PaginatedLeadsResponse:
        page_size = min(page_size, 100)
        page = max(1, page)
        q = select(Lead)
        q = _apply_lead_visibility_rbac(q, user)
        if filters.stage:
            q = q.where(Lead.stage.in_(filters.stage))
        if filters.source:
            q = q.where(Lead.source.in_(filters.source))
        if filters.owner_id is not None and _may_use_owner_id_query_param(user):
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
        tid = get_tenant_id() or user.tenant_id
        latest_map: dict[int, str] = {}
        if rows:
            lids = [int(l.id) for l in rows]
            sa_q = (
                select(SentimentAlert.lead_id, SentimentAlert.sentiment, SentimentAlert.created_at)
                .where(SentimentAlert.tenant_id == tid, SentimentAlert.lead_id.in_(lids))
                .order_by(SentimentAlert.created_at.desc())
            )
            sa_res = await self.db.execute(sa_q)
            for lid, sent, _ca in sa_res.all():
                if int(lid) not in latest_map:
                    latest_map[int(lid)] = sent.value if hasattr(sent, "value") else str(sent)
        owner_map = await _fetch_owner_name_map(user.tenant_id, auth_token)
        items = [
            _lead_to_response(
                lead,
                _mask_email(None),
                _mask_phone(None),
                latest_sentiment=latest_map.get(int(lead.id)),
                owner_name=owner_map.get(int(lead.owner_id)) if lead.owner_id is not None else None,
            )
            for lead in rows
        ]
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
        q = _apply_lead_visibility_rbac(q, user)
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
        tid = get_tenant_id() or user.tenant_id
        ls_row = await self.db.execute(
            select(SentimentAlert.sentiment)
            .where(SentimentAlert.tenant_id == tid, SentimentAlert.lead_id == lead_id)
            .order_by(SentimentAlert.created_at.desc())
            .limit(1)
        )
        ls_one = ls_row.scalar_one_or_none()
        latest_sent = ls_one.value if ls_one and hasattr(ls_one, "value") else None
        return LeadDetailResponse(
            **_lead_to_response(lead, latest_sentiment=latest_sent).model_dump(),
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
        try:
            from app.workers.ai_tasks import schedule_score_lead

            schedule_score_lead(int(lead.id), int(tenant_id), countdown=300)
        except Exception:
            pass
        return _lead_to_response(lead, _mask_email(data.email), _mask_phone(data.phone))

    async def update_lead(self, lead_id: int, data: LeadUpdate, user: CurrentUser) -> Optional[LeadResponse]:
        q = select(Lead).where(Lead.id == lead_id)
        q = _apply_rbac_filter(q, user)
        result = await self.db.execute(q)
        lead = result.scalar_one_or_none()
        if not lead:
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
        try:
            from app.workers.ai_tasks import schedule_score_lead

            schedule_score_lead(int(lead.id), int(lead.tenant_id), countdown=10)
        except Exception:
            pass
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
        if "leads:reassign" not in user.permissions and _normalize_role(user) not in (
            "gerente",
            "manager",
            "admin",
            "super_admin",
        ):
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

    async def create_audio_interaction(
        self,
        lead_id: int,
        audio_contents: bytes,
        audio_content_type: str,
        audio_filename: str,
        user: CurrentUser,
    ) -> LeadInteraction:
        """Upload de áudio no storage; `audio_url` guarda a chave S3/local para o worker baixar."""
        if not settings.USE_LOCAL_STORAGE and not settings.effective_storage_bucket:
            raise HTTPException(
                status_code=503,
                detail={
                    "error": "storage_not_configured",
                    "message": "Defina AWS_S3_BUCKET ou STORAGE_BUCKET, ou USE_LOCAL_STORAGE=true.",
                },
            )

        q = select(Lead).where(
            Lead.id == lead_id,
            Lead.tenant_id == user.tenant_id,
            Lead.deleted_at.is_(None),
        )
        q = _apply_rbac_filter(q, user)
        result = await self.db.execute(q)
        lead = result.scalar_one_or_none()
        if not lead:
            raise HTTPException(status_code=404, detail="Lead não encontrado")

        ext = audio_filename.rsplit(".", 1)[-1] if "." in audio_filename else "bin"
        if len(ext) > 10:
            ext = "bin"
        tenant_id = get_tenant_id() or user.tenant_id
        s3_key = f"audio/{tenant_id}/{lead_id}/{uuid.uuid4()}.{ext}"
        upload_bytes(s3_key, audio_contents, content_type=audio_content_type or "application/octet-stream")

        interaction = LeadInteraction(
            tenant_id=tenant_id,
            lead_id=lead_id,
            user_id=user.user_id,
            channel=InteractionTypeEnum.audio_note,
            content=None,
            audio_url=s3_key,
            transcription_status=TranscriptionStatusEnum.pending,
            transcription_text=None,
            duration_seconds=None,
            extra_metadata={"audio_content_type": audio_content_type},
        )
        self.db.add(interaction)
        await self.db.commit()
        await self.db.refresh(interaction)
        try:
            from app.workers.ai_tasks import schedule_score_lead

            schedule_score_lead(int(lead_id), int(tenant_id), countdown=60)
        except Exception:
            pass
        return interaction


def get_lead_service(db: AsyncSession) -> LeadService:
    return LeadService(db)
