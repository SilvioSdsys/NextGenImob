"""Endpoints IA — lead scoring, sentimento e auditoria (feature analytics_ai)."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.rbac import CurrentUser, get_db, require_permission
from app.middleware.feature_access import require_feature
from app.models.ai import AILeadScore, AIModel, AttendanceAudit, SentimentAlert, SentimentEnum
from app.models.lead import Lead
from app.schemas.ai import (
    AILeadScoreResponse,
    AIModelStatusResponse,
    AttendanceAuditResponse,
    SentimentAlertResponse,
    SentimentSummaryResponse,
    AtRiskLeadItem,
)
from app.workers.ai_tasks import train_lead_scoring_model

router = APIRouter(prefix="/ai", tags=["ai"])


def _sentiment_row(r: SentimentAlert) -> SentimentAlertResponse:
    return SentimentAlertResponse(
        id=r.id,
        tenant_id=r.tenant_id,
        lead_id=int(r.lead_id),
        interaction_id=int(r.interaction_id),
        sentiment=r.sentiment.value,
        confidence=r.confidence,
        summary=r.summary,
        detected_signals=r.detected_signals,
        alert_sent=r.alert_sent,
        alert_sent_at=r.alert_sent_at,
        created_at=r.created_at,
    )


def _audit_row(a: AttendanceAudit) -> AttendanceAuditResponse:
    return AttendanceAuditResponse(
        id=a.id,
        tenant_id=a.tenant_id,
        lead_id=int(a.lead_id),
        user_id=a.user_id,
        interaction_id=int(a.interaction_id),
        overall_score=a.overall_score,
        score_greeting=a.score_greeting,
        score_qualification=a.score_qualification,
        score_pitch=a.score_pitch,
        score_objection=a.score_objection,
        score_next_step=a.score_next_step,
        feedback=a.feedback,
        improvement_tips=a.improvement_tips,
        created_at=a.created_at,
    )


@router.get("/leads/{lead_id}/score", response_model=AILeadScoreResponse)
async def get_lead_score(
    lead_id: int,
    user: CurrentUser = Depends(require_permission("leads:read")),
    db: AsyncSession = Depends(get_db),
    _: None = Depends(require_feature("analytics_ai")),
):
    lead = await db.execute(
        select(Lead).where(
            Lead.id == lead_id,
            Lead.tenant_id == user.tenant_id,
            Lead.deleted_at.is_(None),
        )
    )
    if lead.scalar_one_or_none() is None:
        raise HTTPException(status_code=404, detail="Lead não encontrado")

    row = await db.execute(
        select(AILeadScore).where(
            AILeadScore.lead_id == lead_id,
            AILeadScore.tenant_id == user.tenant_id,
        )
    )
    ai_score = row.scalar_one_or_none()
    if not ai_score:
        raise HTTPException(status_code=404, detail="Score ainda não calculado")
    return AILeadScoreResponse(
        tenant_id=ai_score.tenant_id,
        lead_id=int(ai_score.lead_id),
        score=ai_score.score,
        temperature=ai_score.temperature.value,
        feature_vector=ai_score.feature_vector,
        model_version=ai_score.model_version,
        scored_at=ai_score.scored_at,
    )


@router.post("/train")
async def trigger_training(
    user: CurrentUser = Depends(require_permission("billing:manage")),
    _: None = Depends(require_feature("analytics_ai")),
):
    """
    Dispara treino assíncrono do modelo de lead scoring (Celery).

    Permissões: **billing:manage** + feature **analytics_ai**.
    """
    task = train_lead_scoring_model.delay(user.tenant_id)
    return {"task_id": task.id, "message": "Treino iniciado. Consulte GET /ai/model/status."}


@router.get("/model/status", response_model=AIModelStatusResponse)
async def get_model_status(
    user: CurrentUser = Depends(require_permission("leads:read")),
    db: AsyncSession = Depends(get_db),
    _: None = Depends(require_feature("analytics_ai")),
):
    result = await db.execute(
        select(AIModel).where(
            AIModel.tenant_id == user.tenant_id,
            AIModel.model_type == "lead_scoring",
            AIModel.is_active.is_(True),
        )
    )
    model = result.scalar_one_or_none()
    if not model:
        return AIModelStatusResponse(
            status="no_model",
            message="Nenhum modelo treinado. Use POST /ai/train para treinar.",
        )
    return AIModelStatusResponse(
        status="active",
        version=model.version,
        accuracy=model.accuracy,
        trained_on_count=model.trained_on_count,
        created_at=model.created_at,
    )


@router.get("/leads/{lead_id}/sentiment", response_model=list[SentimentAlertResponse])
async def get_lead_sentiment_history(
    lead_id: int,
    user: CurrentUser = Depends(require_permission("leads:read")),
    db: AsyncSession = Depends(get_db),
    _: None = Depends(require_feature("analytics_ai")),
    limit: int = Query(10, le=50),
):
    ok = await db.execute(
        select(Lead.id).where(
            Lead.id == lead_id,
            Lead.tenant_id == user.tenant_id,
            Lead.deleted_at.is_(None),
        )
    )
    if ok.scalar_one_or_none() is None:
        raise HTTPException(status_code=404, detail="Lead não encontrado")

    result = await db.execute(
        select(SentimentAlert)
        .where(SentimentAlert.lead_id == lead_id, SentimentAlert.tenant_id == user.tenant_id)
        .order_by(SentimentAlert.created_at.desc())
        .limit(limit)
    )
    return [_sentiment_row(r) for r in result.scalars().all()]


@router.get("/analytics/sentiment-summary", response_model=SentimentSummaryResponse)
async def get_sentiment_summary(
    user: CurrentUser = Depends(require_permission("analytics:read")),
    db: AsyncSession = Depends(get_db),
    _: None = Depends(require_feature("analytics_ai")),
    period: str = Query("30d"),
):
    days = {"7d": 7, "30d": 30, "90d": 90}.get(period, 30)
    since = datetime.now(timezone.utc) - timedelta(days=days)

    dist_q = await db.execute(
        select(SentimentAlert.sentiment, func.count().label("cnt"))
        .where(SentimentAlert.tenant_id == user.tenant_id, SentimentAlert.created_at >= since)
        .group_by(SentimentAlert.sentiment)
    )
    distribution: dict[str, int] = {}
    for sent, cnt in dist_q.all():
        key = sent.value if hasattr(sent, "value") else str(sent)
        distribution[key] = int(cnt or 0)

    at_risk_q = await db.execute(
        select(SentimentAlert.lead_id, SentimentAlert.summary, SentimentAlert.detected_signals)
        .where(
            SentimentAlert.tenant_id == user.tenant_id,
            SentimentAlert.sentiment.in_((SentimentEnum.negative, SentimentEnum.very_negative)),
            SentimentAlert.created_at >= since,
        )
        .order_by(SentimentAlert.created_at.desc())
        .limit(20)
    )
    at_risk = [
        AtRiskLeadItem(lead_id=int(r[0]), summary=r[1], detected_signals=r[2])
        for r in at_risk_q.all()
    ]

    return SentimentSummaryResponse(
        distribution=distribution,
        at_risk_leads=at_risk,
        period=period,
    )


@router.get("/users/{user_id}/attendance-audits", response_model=list[AttendanceAuditResponse])
async def get_user_attendance_audits(
    user_id: int,
    user: CurrentUser = Depends(require_permission("leads:read")),
    db: AsyncSession = Depends(get_db),
    _: None = Depends(require_feature("analytics_ai")),
    limit: int = Query(20, le=100),
):
    if user.user_id != user_id and "analytics:read" not in user.permissions:
        raise HTTPException(status_code=403, detail="Sem permissão para ver auditorias deste usuário")

    result = await db.execute(
        select(AttendanceAudit)
        .where(AttendanceAudit.user_id == user_id, AttendanceAudit.tenant_id == user.tenant_id)
        .order_by(AttendanceAudit.created_at.desc())
        .limit(limit)
    )
    return [_audit_row(a) for a in result.scalars().all()]


@router.get("/analytics/attendance-ranking")
async def get_attendance_ranking(
    user: CurrentUser = Depends(require_permission("analytics:read")),
    db: AsyncSession = Depends(get_db),
    _: None = Depends(require_feature("analytics_ai")),
    period: str = Query("30d"),
):
    days = {"7d": 7, "30d": 30, "90d": 90}.get(period, 30)
    since = datetime.now(timezone.utc) - timedelta(days=days)

    result = await db.execute(
        select(
            AttendanceAudit.user_id,
            func.avg(AttendanceAudit.overall_score).label("avg_score"),
            func.count().label("audits_count"),
            func.avg(AttendanceAudit.score_qualification).label("avg_qualification"),
            func.avg(AttendanceAudit.score_pitch).label("avg_pitch"),
        )
        .where(AttendanceAudit.tenant_id == user.tenant_id, AttendanceAudit.created_at >= since)
        .group_by(AttendanceAudit.user_id)
        .order_by(func.avg(AttendanceAudit.overall_score).desc())
    )
    return [dict(row._mapping) for row in result.all()]
