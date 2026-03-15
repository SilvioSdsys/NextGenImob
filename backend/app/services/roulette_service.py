"""
RouletteService: algoritmos de seleção de corretor (round_robin, performance, availability, specialty)
e gerenciamento de disponibilidade (heartbeat, temporarily unavailable).
"""
import logging
from datetime import datetime, timedelta, timezone
from typing import Optional

import redis
from sqlalchemy import select, func, and_, or_
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.models.lead import Lead, LeadStageEnum
from app.models.roulette import (
    RouletteConfig,
    RouletteAssignment,
    AssignmentStatusEnum,
    DistributionModeEnum,
)

logger = logging.getLogger(__name__)

BROKER_UNAVAILABLE_TTL = 1800
BROKER_HEARTBEAT_TTL = 90
PERF_SCORE_CACHE_TTL = 600


def _redis_client() -> redis.Redis:
    return redis.from_url(settings.REDIS_URL, decode_responses=True)


class RouletteService:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def _eligible_brokers(
        self,
        config: RouletteConfig,
        skip_user_ids: list[int],
    ) -> list[dict]:
        """Lista de corretores ativos do config, não em skip, não temporariamente indisponíveis."""
        brokers = config.brokers or []
        skip_set = set(skip_user_ids or [])
        eligible = []
        for b in brokers:
            if not isinstance(b, dict):
                continue
            if not b.get("active", True):
                continue
            uid = b.get("user_id")
            if uid is None:
                continue
            try:
                uid = int(uid)
            except (TypeError, ValueError):
                continue
            if uid in skip_set:
                continue
            if not self.is_broker_available(config.tenant_id, uid):
                continue
            eligible.append(b)
        return eligible

    async def select_next_broker(
        self,
        config: RouletteConfig,
        lead: Lead,
        skip_user_ids: list[int],
    ) -> Optional[int]:
        """Dispatcher por distribution_mode. Retorna user_id ou None."""
        mode = config.distribution_mode
        if mode == DistributionModeEnum.round_robin:
            return await self._select_round_robin(config, skip_user_ids)
        if mode == DistributionModeEnum.performance:
            return await self._select_performance(config, lead, skip_user_ids)
        if mode == DistributionModeEnum.availability:
            return await self._select_availability(config, skip_user_ids)
        if mode == DistributionModeEnum.specialty:
            return await self._select_specialty(config, lead, skip_user_ids)
        return None

    async def _select_round_robin(
        self,
        config: RouletteConfig,
        skip_user_ids: list[int],
    ) -> Optional[int]:
        eligible = sorted(
            await self._eligible_brokers(config, skip_user_ids),
            key=lambda x: x.get("order", 0),
        )
        if not eligible:
            return None
        # Último aceito para este development
        result = await self.db.execute(
            select(RouletteAssignment.user_id)
            .where(
                RouletteAssignment.tenant_id == config.tenant_id,
                RouletteAssignment.status == AssignmentStatusEnum.accepted,
                RouletteAssignment.lead_id.in_(
                    select(Lead.id).where(
                        Lead.development_interest_id == config.development_id,
                        Lead.deleted_at.is_(None),
                    )
                ),
            )
            .order_by(RouletteAssignment.assigned_at.desc())
            .limit(1)
        )
        last_accepted = result.scalar_one_or_none()
        user_ids = [int(b.get("user_id")) for b in eligible if b.get("user_id") is not None]
        if last_accepted is None or last_accepted not in user_ids:
            return user_ids[0] if user_ids else None
        idx = user_ids.index(last_accepted)
        next_idx = (idx + 1) % len(user_ids)
        return user_ids[next_idx]

    async def _select_performance(
        self,
        config: RouletteConfig,
        lead: Lead,
        skip_user_ids: list[int],
    ) -> Optional[int]:
        eligible = await self._eligible_brokers(config, skip_user_ids)
        if not eligible:
            return None
        user_ids = [int(b["user_id"]) for b in eligible if b.get("user_id") is not None]
        if not user_ids:
            return None
        # Taxa de conversão últimos 30 dias por user_id
        since = datetime.now(timezone.utc) - timedelta(days=30)
        from sqlalchemy import case

        q = (
            select(
                Lead.owner_id,
                (
                    func.count(case((Lead.stage == LeadStageEnum.won, 1)))
                    / func.nullif(func.count(Lead.id), 0)
                ).label("rate"),
            )
            .where(
                Lead.tenant_id == config.tenant_id,
                Lead.deleted_at.is_(None),
                Lead.owner_id.in_(user_ids),
                Lead.created_at >= since,
            )
            .group_by(Lead.owner_id)
        )
        result = await self.db.execute(q)
        rows = result.all()
        rate_by_user = {r[0]: float(r[1] or 0) for r in rows}
        for uid in user_ids:
            if uid not in rate_by_user:
                rate_by_user[uid] = 0.5
        best = max(user_ids, key=lambda u: rate_by_user.get(u, 0.5))
        return best

    async def _select_availability(
        self,
        config: RouletteConfig,
        skip_user_ids: list[int],
    ) -> Optional[int]:
        eligible = await self._eligible_brokers(config, skip_user_ids)
        if not eligible:
            return None
        r = _redis_client()
        online_ids = []
        for b in eligible:
            uid = b.get("user_id")
            if uid is None:
                continue
            uid = int(uid)
            key = f"broker:heartbeat:{config.tenant_id}:{uid}"
            try:
                if r.get(key):
                    online_ids.append(uid)
            except Exception:
                pass
        candidates = online_ids if online_ids else [int(b["user_id"]) for b in eligible if b.get("user_id")]
        if not candidates:
            return None
        # Contar leads ativos por owner
        active_stages = [
            LeadStageEnum.new,
            LeadStageEnum.contacted,
            LeadStageEnum.qualified,
            LeadStageEnum.visit_scheduled,
            LeadStageEnum.visiting,
            LeadStageEnum.proposal,
            LeadStageEnum.negotiating,
        ]
        q = (
            select(Lead.owner_id, func.count(Lead.id).label("cnt"))
            .where(
                Lead.tenant_id == config.tenant_id,
                Lead.deleted_at.is_(None),
                Lead.owner_id.in_(candidates),
                Lead.stage.in_(active_stages),
            )
            .group_by(Lead.owner_id)
        )
        result = await self.db.execute(q)
        rows = result.all()
        count_by_user = {r[0]: r[1] for r in rows}
        for u in candidates:
            count_by_user.setdefault(u, 0)
        best = min(candidates, key=lambda u: count_by_user.get(u, 0))
        return best

    async def _select_specialty(
        self,
        config: RouletteConfig,
        lead: Lead,
        skip_user_ids: list[int],
    ) -> Optional[int]:
        eligible = await self._eligible_brokers(config, skip_user_ids)
        if not eligible:
            return None
        lead_tags = set((lead.tags or []) if isinstance(lead.tags, list) else [])
        best_match = None
        best_count = -1
        for b in eligible:
            specialties = b.get("specialties") or []
            if not isinstance(specialties, list):
                specialties = []
            spec_set = set(str(s) for s in specialties)
            match_count = len(lead_tags & spec_set)
            if match_count > best_count:
                best_count = match_count
                best_match = int(b["user_id"]) if b.get("user_id") is not None else None
        if best_match is not None:
            return best_match
        return await self._select_round_robin(config, skip_user_ids)

    async def mark_broker_temporarily_unavailable(
        self,
        tenant_id: int,
        user_id: int,
        duration_seconds: int = BROKER_UNAVAILABLE_TTL,
    ) -> None:
        key = f"broker:unavailable:{tenant_id}:{user_id}"
        try:
            r = _redis_client()
            r.setex(key, duration_seconds, "1")
        except Exception as e:
            logger.warning("redis_unavailable_mark_failed", extra={"key": key, "error": str(e)})

    def is_broker_available(self, tenant_id: int, user_id: int) -> bool:
        key = f"broker:unavailable:{tenant_id}:{user_id}"
        try:
            r = _redis_client()
            return r.get(key) is None
        except Exception:
            return True

    async def update_broker_heartbeat(self, tenant_id: int, user_id: int) -> None:
        key = f"broker:heartbeat:{tenant_id}:{user_id}"
        try:
            r = _redis_client()
            r.setex(key, BROKER_HEARTBEAT_TTL, "1")
        except Exception as e:
            logger.warning("redis_heartbeat_failed", extra={"key": key, "error": str(e)})
