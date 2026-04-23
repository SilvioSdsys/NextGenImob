"""
Tasks Celery — Lead scoring preditivo (ML + fallback regras).
"""

from __future__ import annotations

import logging
import os
from datetime import datetime, timezone

from sqlalchemy import select, update

from app.core.database import sync_session_factory
from app.models.ai import (
    AILeadScore,
    AttendanceAudit,
    SentimentAlert,
    SentimentEnum,
)
from app.models.billing import CreditTypeEnum, SubscriptionPlan, SubscriptionStatusEnum, TenantSubscription
from app.models.lead import Lead, LeadStageEnum
from app.models.lead_interaction import InteractionTypeEnum, LeadInteraction
from app.services.attendance_audit_service import audit_attendance
from app.services.billing_credits_sync import debit_credits_sync, has_sufficient_credits_sync
from app.services.sentiment_service import analyze_sentiment, should_alert_manager
from app.services.lead_scoring_service import (
    extract_features,
    get_active_model_row,
    predict_ml_probability,
    rules_based_score,
    score_to_temperature,
    tenant_has_analytics_ai_sync,
    train_model,
)
from app.workers.celery_app import celery_app

logger = logging.getLogger(__name__)


@celery_app.task(name="ai.warmup_forecast_cache")
def warmup_forecast_cache() -> None:
    """
    Celery Beat: segunda 06:00 — pré-computa forecast 30d/90d por tenant ativo no Redis.
    """
    import redis

    from app.core.config import settings
    from app.models.billing import SubscriptionStatusEnum, TenantSubscription
    from app.services.analytics_forecast_service import get_forecast_sync
    from sqlalchemy import select

    r = redis.from_url(settings.REDIS_URL, decode_responses=True)
    with sync_session_factory() as db:
        tenant_ids = db.execute(
            select(TenantSubscription.tenant_id).where(
                TenantSubscription.status.in_(
                    [
                        SubscriptionStatusEnum.active,
                        SubscriptionStatusEnum.past_due,
                        SubscriptionStatusEnum.grace_period,
                    ]
                )
            )
        ).scalars().all()

        for tid in tenant_ids:
            try:
                for period in ("30d", "90d"):
                    get_forecast_sync(tenant_id=tid, period=period, development_id=None, db=db, redis_sync=r)
            except Exception as e:
                logger.warning("warmup_forecast_cache tenant=%s: %s", tid, e)


@celery_app.task(name="ai.score_lead", bind=True, max_retries=2)
def score_lead(self, lead_id: int, tenant_id: int) -> None:
    with sync_session_factory() as db:
        lead = db.execute(
            select(Lead).where(Lead.id == lead_id, Lead.tenant_id == tenant_id, Lead.deleted_at.is_(None))
        ).scalar_one_or_none()
        if not lead:
            logger.warning("ai.score_lead: lead %s não encontrado no tenant %s", lead_id, tenant_id)
            return

        score: float | None = None
        model_version: str | None = None
        used_ml = False

        active = get_active_model_row(db, tenant_id)
        ml_path: str | None = None
        if active and active.local_path and os.path.isfile(active.local_path):
            ml_path = active.local_path

        # Saldo verificado antes da inferência; débito só após predição bem-sucedida (Prompt 6-A).
        if tenant_has_analytics_ai_sync(db, tenant_id) and ml_path:
            if has_sufficient_credits_sync(db, tenant_id, CreditTypeEnum.ai, 1):
                prob = predict_ml_probability(lead_id, ml_path, db)
                if prob is not None:
                    debited = debit_credits_sync(
                        tenant_id=tenant_id,
                        credit_type=CreditTypeEnum.ai,
                        amount=1,
                        reference_type="ai_lead_scoring",
                        reference_id=int(lead_id),
                        description=f"Lead scoring ML lead_id={lead_id}",
                        user_id=None,
                        db=db,
                    )
                    if debited:
                        score = prob
                        model_version = active.version
                        used_ml = True
                    else:
                        logger.info(
                            "ai.score_lead: saldo ai esgotado na hora do débito (corrida) lead=%s",
                            lead_id,
                        )
                else:
                    logger.info("ai.score_lead: inferência ML falhou lead=%s", lead_id)
            else:
                logger.info("ai.score_lead: saldo ai insuficiente — fallback regras lead=%s", lead_id)

        if score is None:
            rb = rules_based_score(lead_id, db)
            if rb is None:
                logger.info("ai.score_lead: score indisponível lead=%s", lead_id)
                return
            score = rb
            model_version = None

        label = score_to_temperature(score)
        feats = extract_features(lead_id, db)
        feats_dict = feats if isinstance(feats, dict) else None

        existing = db.execute(select(AILeadScore).where(AILeadScore.lead_id == lead_id)).scalar_one_or_none()
        now = datetime.now(timezone.utc)
        if existing:
            existing.score = float(score)
            existing.temperature = label
            existing.feature_vector = feats_dict
            existing.model_version = model_version
            existing.scored_at = now
        else:
            db.add(
                AILeadScore(
                    tenant_id=tenant_id,
                    lead_id=lead_id,
                    score=float(score),
                    temperature=label,
                    feature_vector=feats_dict,
                    model_version=model_version,
                    scored_at=now,
                )
            )

        pct = max(0, min(100, int(round(float(score) * 100))))
        db.execute(
            update(Lead)
            .where(Lead.id == lead_id)
            .values(score=pct, score_label=label)
        )
        db.commit()
        logger.info(
            "ai.score_lead: lead=%s score=%.3f label=%s ml=%s",
            lead_id,
            score,
            label.value,
            used_ml,
        )


@celery_app.task(name="ai.rescore_all_leads")
def rescore_all_leads(tenant_id: int) -> None:
    with sync_session_factory() as db:
        lead_ids = (
            db.execute(
                select(Lead.id).where(
                    Lead.tenant_id == tenant_id,
                    Lead.stage.not_in([LeadStageEnum.won, LeadStageEnum.lost]),
                    Lead.deleted_at.is_(None),
                )
            )
            .scalars()
            .all()
        )
    for lid in lead_ids:
        score_lead.delay(int(lid), tenant_id)
    logger.info("ai.rescore_all_leads: enfileirados %s leads tenant=%s", len(lead_ids), tenant_id)


@celery_app.task(name="ai.train_lead_scoring_model")
def train_lead_scoring_model(tenant_id: int) -> dict:
    result: dict = {}
    with sync_session_factory() as db:
        try:
            result = train_model(tenant_id, db)
            logger.info("ai.train_lead_scoring_model: tenant=%s ok %s", tenant_id, result)
        except ValueError as e:
            logger.warning("ai.train_lead_scoring_model: tenant=%s abortado %s", tenant_id, e)
            return {"error": str(e)}
    rescore_all_leads.delay(tenant_id)
    return result


@celery_app.task(name="ai.train_lead_scoring_model_all_tenants")
def train_lead_scoring_model_all_tenants() -> None:
    with sync_session_factory() as db:
        q = (
            select(TenantSubscription.tenant_id)
            .join(SubscriptionPlan, SubscriptionPlan.id == TenantSubscription.plan_id)
            .where(
                TenantSubscription.status == SubscriptionStatusEnum.active,
                SubscriptionPlan.features_enabled.contains(["analytics_ai"]),
            )
        )
        tenant_ids = db.execute(q).scalars().all()
    for tid in tenant_ids:
        train_lead_scoring_model.delay(int(tid))
    logger.info("ai.train_all: disparados %s tenants", len(tenant_ids))


def schedule_score_lead(lead_id: int, tenant_id: int, countdown: int) -> None:
    """Helper para enfileirar com countdown (HTTP não depende de Celery no ar)."""
    try:
        score_lead.apply_async(args=[lead_id, tenant_id], countdown=countdown)
    except Exception as e:
        logger.debug("schedule_score_lead falhou (celery indisponível?): %s", e)


_SKIP_SENTIMENT_CHANNELS = frozenset(
    {
        InteractionTypeEnum.system,
        InteractionTypeEnum.stage_change,
    }
)


def _interaction_skip_ai_metadata(meta: dict | None) -> bool:
    if not meta or not isinstance(meta, dict):
        return False
    src = str(meta.get("source") or meta.get("kind") or "")
    return src in ("roulette", "assignment", "roulette_assignment")


def _parse_sentiment(value: str) -> SentimentEnum:
    try:
        return SentimentEnum(value)
    except ValueError:
        return SentimentEnum.neutral


def _send_sentiment_alert_to_manager(lead_id: int, tenant_id: int, result: dict) -> None:
    logger.warning(
        "ALERTA GERENTE: lead=%s tenant=%s sentiment=%s — %s",
        lead_id,
        tenant_id,
        result.get("sentiment"),
        result.get("summary"),
    )


@celery_app.task(name="ai.analyze_sentiment", bind=True, max_retries=2)
def analyze_sentiment_task(self, interaction_id: int, tenant_id: int) -> None:
    """Análise de sentimento (1 crédito AI; antes da chamada OpenAI)."""
    with sync_session_factory() as db:
        if not tenant_has_analytics_ai_sync(db, tenant_id):
            return

        dup = db.execute(
            select(SentimentAlert).where(SentimentAlert.interaction_id == interaction_id)
        ).scalar_one_or_none()
        if dup:
            return

        interaction = db.execute(
            select(LeadInteraction).where(
                LeadInteraction.id == interaction_id,
                LeadInteraction.tenant_id == tenant_id,
            )
        ).scalar_one_or_none()
        if not interaction:
            return

        if interaction.channel in _SKIP_SENTIMENT_CHANNELS or _interaction_skip_ai_metadata(
            interaction.extra_metadata
        ):
            return

        text = (interaction.content or "") + "\n" + (interaction.transcription_text or "")
        text = text.strip()
        if len(text) < 10:
            return

        if not has_sufficient_credits_sync(db, tenant_id, CreditTypeEnum.ai, 1):
            logger.warning(
                "ai.analyze_sentiment: créditos AI insuficientes tenant=%s interaction=%s",
                tenant_id,
                interaction_id,
            )
            return

        debited = debit_credits_sync(
            tenant_id=tenant_id,
            credit_type=CreditTypeEnum.ai,
            amount=1,
            reference_type="sentiment_analysis",
            reference_id=int(interaction_id),
            description=f"Análise de sentimento interação #{interaction_id}",
            user_id=None,
            db=db,
        )
        if not debited:
            logger.warning("ai.analyze_sentiment: débito falhou tenant=%s", tenant_id)
            return

        lead = db.execute(select(Lead).where(Lead.id == interaction.lead_id)).scalar_one_or_none()
        stage_val = lead.stage.value if lead and hasattr(lead.stage, "value") else "desconhecido"
        context = f"Stage: {stage_val}"

        result = analyze_sentiment(text, context)
        sentiment = _parse_sentiment(str(result.get("sentiment") or "neutral"))
        confidence = float(result.get("confidence") or 0.5)
        signals = result.get("detected_signals") or []
        if not isinstance(signals, list):
            signals = []

        alert = SentimentAlert(
            tenant_id=tenant_id,
            lead_id=interaction.lead_id,
            interaction_id=interaction_id,
            sentiment=sentiment,
            confidence=confidence,
            summary=result.get("summary"),
            detected_signals=signals,
            raw_response=result.get("raw"),
        )
        now = datetime.now(timezone.utc)
        if should_alert_manager(sentiment.value, confidence, signals):
            alert.alert_sent = True
            alert.alert_sent_at = now
            _send_sentiment_alert_to_manager(interaction.lead_id, tenant_id, result)

        db.add(alert)
        db.commit()
        logger.info(
            "ai.analyze_sentiment: interaction=%s sentiment=%s conf=%.2f",
            interaction_id,
            sentiment.value,
            confidence,
        )


@celery_app.task(name="ai.audit_attendance", bind=True, max_retries=2)
def audit_attendance_task(self, interaction_id: int, tenant_id: int, user_id: int) -> None:
    """Auditoria de atendimento (1 crédito AI antes da OpenAI)."""
    with sync_session_factory() as db:
        if not tenant_has_analytics_ai_sync(db, tenant_id):
            return

        dup = db.execute(
            select(AttendanceAudit).where(AttendanceAudit.interaction_id == interaction_id)
        ).scalar_one_or_none()
        if dup:
            return

        interaction = db.execute(
            select(LeadInteraction).where(
                LeadInteraction.id == interaction_id,
                LeadInteraction.tenant_id == tenant_id,
            )
        ).scalar_one_or_none()
        if not interaction:
            return

        text = (interaction.transcription_text or interaction.content or "").strip()
        if len(text) < 50:
            return

        if not has_sufficient_credits_sync(db, tenant_id, CreditTypeEnum.ai, 1):
            logger.warning(
                "ai.audit_attendance: créditos AI insuficientes tenant=%s interaction=%s",
                tenant_id,
                interaction_id,
            )
            return

        debited = debit_credits_sync(
            tenant_id=tenant_id,
            credit_type=CreditTypeEnum.ai,
            amount=1,
            reference_type="attendance_audit",
            reference_id=int(interaction_id),
            description=f"Auditoria de atendimento interação #{interaction_id}",
            user_id=user_id,
            db=db,
        )
        if not debited:
            return

        lead = db.execute(select(Lead).where(Lead.id == interaction.lead_id)).scalar_one_or_none()
        dev = lead.development_interest_id if lead else None
        st = lead.stage.value if lead and hasattr(lead.stage, "value") else "?"
        context = f"Empreendimento (id): {dev}, Stage: {st}"

        result = audit_attendance(text, context)
        audit = AttendanceAudit(
            tenant_id=tenant_id,
            lead_id=interaction.lead_id,
            user_id=user_id,
            interaction_id=interaction_id,
            overall_score=float(result.get("overall_score") or 0.0),
            score_greeting=_opt_float(result.get("score_greeting")),
            score_qualification=_opt_float(result.get("score_qualification")),
            score_pitch=_opt_float(result.get("score_pitch")),
            score_objection=_opt_float(result.get("score_objection")),
            score_next_step=_opt_float(result.get("score_next_step")),
            feedback=result.get("feedback"),
            improvement_tips=result.get("improvement_tips")
            if isinstance(result.get("improvement_tips"), list)
            else [],
            raw_response=result.get("raw"),
        )
        db.add(audit)
        db.commit()
        logger.info(
            "ai.audit_attendance: interaction=%s score=%.1f",
            interaction_id,
            audit.overall_score,
        )


def _opt_float(v) -> float | None:
    if v is None:
        return None
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def schedule_analyze_sentiment(interaction_id: int, tenant_id: int, countdown: int = 5) -> None:
    try:
        analyze_sentiment_task.apply_async(args=[interaction_id, tenant_id], countdown=countdown)
    except Exception as e:
        logger.debug("schedule_analyze_sentiment falhou: %s", e)


def schedule_audit_attendance(interaction_id: int, tenant_id: int, user_id: int, countdown: int = 10) -> None:
    try:
        audit_attendance_task.apply_async(
            args=[interaction_id, tenant_id, user_id],
            countdown=countdown,
        )
    except Exception as e:
        logger.debug("schedule_audit_attendance falhou: %s", e)
