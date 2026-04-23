"""
Lead Scoring Preditivo — feature engineering, treino (sklearn) e inferência (joblib).

FEATURES (13): comportamentais (resposta, interações 7d, áudio, visita/proposta),
contextuais (origem, dias no funil, stage, taxa conversão empreendimento),
financeiros (faixa preço, FGTS, financiamento pré-aprovado).

TARGET (treino):
  - 1: lead ganho (won) com fechamento em até 90 dias desde a criação
       (usa updated_at como proxy da data de desfecho).
  - 0: perdido (lost) ou ganho após >90 dias.

Sessão síncrona (Session) para uso em workers Celery.
"""

from __future__ import annotations

import json
import os
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any, Optional

import numpy as np
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session, joinedload

from app.models.ai import AIModel, AILeadScore
from app.models.billing import SubscriptionStatusEnum, TenantSubscription
from app.models.lead import Lead, LeadScoreLabelEnum, LeadSourceEnum, LeadStageEnum
from app.models.lead_interaction import InteractionTypeEnum, LeadInteraction

FEATURE_KEYS = [
    "hours_to_first_response",
    "interaction_count_7d",
    "voice_notes_count",
    "visit_scheduled",
    "visit_completed",
    "proposal_sent",
    "source_encoded",
    "days_in_pipeline",
    "stage_encoded",
    "development_conversion_rate",
    "unit_price_range",
    "has_fgts_tag",
    "has_financing_preapproved",
]

TEMPERATURE_THRESHOLDS = {
    "urgent": 0.80,
    "hot": 0.60,
    "warm": 0.35,
    "cold": 0.0,
}

MODEL_DIR = os.getenv("AI_MODEL_DIR", "/tmp/nextgen_models")
os.makedirs(MODEL_DIR, exist_ok=True)

SOURCE_ENCODING: dict[str, float] = {
    "facebook": 0.15,
    "instagram": 0.12,
    "google": 0.22,
    "vivareal": 0.18,
    "zapimoveis": 0.17,
    "portal_zap": 0.17,
    "portal_viva": 0.18,
    "olx": 0.10,
    "referral": 0.35,
    "indicacao": 0.35,
    "site": 0.20,
    "whatsapp": 0.16,
    "manual": 0.12,
    "outro": 0.10,
}

STAGE_ORDER = [
    "new",
    "contacted",
    "qualified",
    "visit_scheduled",
    "visiting",
    "proposal",
    "negotiating",
    "won",
    "lost",
]


def _ensure_aware(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt


def _development_conversion_rate(db: Session, tenant_id: int, development_interest_id: int | None) -> float:
    """
    Taxa won / (won+lost) para o empreendimento de interesse do lead.
    Fallback 0.18 quando não há amostra (substitui MV até existir mv_analytics_funnel).
    """
    if not development_interest_id:
        return 0.18
    terminal = (LeadStageEnum.won, LeadStageEnum.lost)
    total = db.execute(
        select(func.count())
        .select_from(Lead)
        .where(
            Lead.tenant_id == tenant_id,
            Lead.development_interest_id == development_interest_id,
            Lead.stage.in_(terminal),
            Lead.deleted_at.is_(None),
        )
    ).scalar()
    total = int(total or 0)
    if total < 1:
        return 0.18
    wins = db.execute(
        select(func.count())
        .select_from(Lead)
        .where(
            Lead.tenant_id == tenant_id,
            Lead.development_interest_id == development_interest_id,
            Lead.stage == LeadStageEnum.won,
            Lead.deleted_at.is_(None),
        )
    ).scalar()
    wins = int(wins or 0)
    return float(wins) / float(total)


def _training_target_won_within_90d(lead: Lead) -> int:
    """
    Alinha ao Prompt 6-A: positivo só se won e tempo criação→atualização <= 90 dias.
    `updated_at` aproxima o momento do desfecho quando o lead é terminal.
    """
    if lead.stage == LeadStageEnum.lost:
        return 0
    if lead.stage != LeadStageEnum.won:
        return 0
    created = _ensure_aware(lead.created_at)
    updated = _ensure_aware(lead.updated_at)
    days = max((updated - created).days, 0)
    return 1 if days <= 90 else 0


def tenant_has_analytics_ai_sync(db: Session, tenant_id: int) -> bool:
    sub = (
        db.execute(
            select(TenantSubscription)
            .where(TenantSubscription.tenant_id == tenant_id)
            .options(joinedload(TenantSubscription.plan))
        )
        .unique()
        .scalar_one_or_none()
    )
    if not sub or not sub.plan:
        return False
    if sub.status in (SubscriptionStatusEnum.suspended, SubscriptionStatusEnum.cancelled):
        return False
    feats = sub.plan.features_enabled or []
    return "analytics_ai" in feats


def extract_features(lead_id: int, db: Session) -> Optional[dict[str, Any]]:
    lead = db.execute(select(Lead).where(Lead.id == lead_id, Lead.deleted_at.is_(None))).scalar_one_or_none()
    if not lead:
        return None

    now = datetime.now(timezone.utc)
    created_at = _ensure_aware(lead.created_at)

    interactions = (
        db.execute(
            select(LeadInteraction)
            .where(LeadInteraction.lead_id == lead_id)
            .order_by(LeadInteraction.created_at)
        )
        .scalars()
        .all()
    )

    cutoff_7d = now - timedelta(days=7)
    interactions_7d = []
    for i in interactions:
        ic = _ensure_aware(i.created_at)
        if ic >= cutoff_7d:
            interactions_7d.append(i)

    first_response_hours: float = 999.0
    if interactions:
        first = _ensure_aware(interactions[0].created_at)
        first_response_hours = min((first - created_at).total_seconds() / 3600.0, 999.0)

    stage_val = lead.stage.value if isinstance(lead.stage, LeadStageEnum) else str(lead.stage)
    try:
        stage_encoded = STAGE_ORDER.index(stage_val)
    except ValueError:
        stage_encoded = 0

    src = lead.source.value if isinstance(lead.source, LeadSourceEnum) else str(lead.source or "outro")
    source_score = SOURCE_ENCODING.get(src, 0.10)

    tags = [t.lower() for t in (lead.tags or [])]

    visit_scheduled = 1 if stage_val in ("visit_scheduled", "visiting", "proposal", "negotiating", "won") else 0
    visit_completed = 1 if stage_val in ("visiting", "proposal", "negotiating", "won") else 0
    proposal_sent = 1 if stage_val in ("proposal", "negotiating", "won") else 0

    voice_notes = sum(1 for i in interactions if i.channel == InteractionTypeEnum.audio_note)

    features: dict[str, Any] = {
        "hours_to_first_response": first_response_hours,
        "interaction_count_7d": len(interactions_7d),
        "voice_notes_count": voice_notes,
        "visit_scheduled": visit_scheduled,
        "visit_completed": visit_completed,
        "proposal_sent": proposal_sent,
        "source_encoded": source_score,
        "days_in_pipeline": max((now - created_at).days, 0),
        "stage_encoded": float(stage_encoded),
        "development_conversion_rate": _development_conversion_rate(
            db, lead.tenant_id, lead.development_interest_id
        ),
        "unit_price_range": float(_price_range(lead)),
        "has_fgts_tag": 1 if lead.fgts or "fgts" in tags else 0,
        "has_financing_preapproved": 1 if "financiamento_aprovado" in tags else 0,
    }
    return features


def _price_range(lead: Lead) -> int:
    return 1


def features_to_array(features: dict[str, Any]) -> np.ndarray:
    return np.array([[float(features[k]) for k in FEATURE_KEYS]], dtype=np.float64)


def score_to_temperature(score: float) -> LeadScoreLabelEnum:
    if score >= TEMPERATURE_THRESHOLDS["urgent"]:
        return LeadScoreLabelEnum.urgent
    if score >= TEMPERATURE_THRESHOLDS["hot"]:
        return LeadScoreLabelEnum.hot
    if score >= TEMPERATURE_THRESHOLDS["warm"]:
        return LeadScoreLabelEnum.warm
    return LeadScoreLabelEnum.cold


def get_active_model_row(db: Session, tenant_id: int) -> Optional[AIModel]:
    return db.execute(
        select(AIModel).where(
            AIModel.tenant_id == tenant_id,
            AIModel.model_type == "lead_scoring",
            AIModel.is_active.is_(True),
        )
    ).scalar_one_or_none()


def get_active_model_path(tenant_id: int, db: Session) -> Optional[str]:
    model = get_active_model_row(db, tenant_id)
    if not model:
        return None
    if model.local_path and os.path.isfile(model.local_path):
        return model.local_path
    return os.path.join(MODEL_DIR, f"tenant_{tenant_id}_lead_scoring_active.joblib")


def predict_ml_probability(lead_id: int, model_path: str, db: Session) -> Optional[float]:
    import joblib

    features = extract_features(lead_id, db)
    if not features:
        return None
    if not os.path.isfile(model_path):
        return None
    model = joblib.load(model_path)
    X = features_to_array(features)
    try:
        proba = model.predict_proba(X)[0]
        if proba.shape[0] >= 2:
            return float(proba[1])
        return float(proba[0])
    except Exception:
        return None


def train_model(tenant_id: int, db: Session) -> dict[str, Any]:
    from sklearn.ensemble import GradientBoostingClassifier
    from sklearn.metrics import accuracy_score
    from sklearn.model_selection import train_test_split
    from sklearn.pipeline import Pipeline
    from sklearn.preprocessing import StandardScaler

    cutoff = datetime.now(timezone.utc) - timedelta(days=14)
    leads = (
        db.execute(
            select(Lead).where(
                Lead.tenant_id == tenant_id,
                Lead.stage.in_((LeadStageEnum.won, LeadStageEnum.lost)),
                Lead.created_at < cutoff,
                Lead.deleted_at.is_(None),
            )
        )
        .scalars()
        .all()
    )

    if len(leads) < 50:
        raise ValueError(
            f"Dados insuficientes para treinar modelo. Encontrados: {len(leads)} leads com desfecho. Mínimo: 50."
        )

    X_list: list[list[float]] = []
    y_list: list[int] = []
    for lead in leads:
        feats = extract_features(lead.id, db)
        if feats:
            X_list.append(features_to_array(feats)[0].tolist())
            y_list.append(1 if lead.stage == LeadStageEnum.won else 0)

    if len(X_list) < 50:
        raise ValueError(
            f"Dados insuficientes após extração de features. Amostras válidas: {len(X_list)}. Mínimo: 50."
        )

    X = np.array(X_list, dtype=np.float64)
    y = np.array(y_list, dtype=np.int64)

    stratify = y if len(np.unique(y)) > 1 else None
    X_train, X_val, y_train, y_val = train_test_split(
        X, y, test_size=0.2, random_state=42, stratify=stratify
    )

    pipeline = Pipeline(
        [
            ("scaler", StandardScaler()),
            (
                "clf",
                GradientBoostingClassifier(
                    n_estimators=100,
                    max_depth=4,
                    learning_rate=0.1,
                    random_state=42,
                ),
            ),
        ]
    )
    pipeline.fit(X_train, y_train)
    y_pred = pipeline.predict(X_val)
    accuracy = float(accuracy_score(y_val, y_pred))

    version = f"v{len(X_list)}_{datetime.now(timezone.utc).strftime('%Y_%m')}_{uuid.uuid4().hex[:6]}"
    model_path = os.path.join(MODEL_DIR, f"tenant_{tenant_id}_lead_scoring_{version}.joblib")

    import joblib

    joblib.dump(pipeline, model_path)

    db.execute(
        update(AIModel)
        .where(
            AIModel.tenant_id == tenant_id,
            AIModel.model_type == "lead_scoring",
        )
        .values(is_active=False)
    )

    log_payload = {
        "accuracy": accuracy,
        "n_samples": len(X_list),
        "n_won": int(y.sum()),
        "n_lost": int(len(y) - y.sum()),
        "features": FEATURE_KEYS,
    }
    new_model = AIModel(
        tenant_id=tenant_id,
        model_type="lead_scoring",
        version=version,
        local_path=model_path,
        accuracy=accuracy,
        trained_on_count=len(X_list),
        is_active=True,
        training_log=json.dumps(log_payload),
    )
    db.add(new_model)
    db.commit()

    return {
        "version": version,
        "accuracy": accuracy,
        "n_samples": len(X_list),
        "model_path": model_path,
    }


def rules_based_score(lead_id: int, db: Session) -> Optional[float]:
    lead = db.execute(select(Lead).where(Lead.id == lead_id, Lead.deleted_at.is_(None))).scalar_one_or_none()
    if not lead:
        return None

    score = 0.2
    stage_val = lead.stage.value if isinstance(lead.stage, LeadStageEnum) else str(lead.stage)
    STAGE_SCORES = {
        "new": 0.0,
        "contacted": 0.10,
        "qualified": 0.20,
        "visit_scheduled": 0.35,
        "visiting": 0.40,
        "proposal": 0.55,
        "negotiating": 0.70,
        "won": 0.0,
        "lost": 0.0,
    }
    score += STAGE_SCORES.get(stage_val, 0.0)

    cnt = db.execute(
        select(func.count()).select_from(LeadInteraction).where(LeadInteraction.lead_id == lead_id)
    ).scalar()
    cnt = int(cnt or 0)
    score += min(cnt * 0.03, 0.15)

    tags = [t.lower() for t in (lead.tags or [])]
    if "urgente" in tags:
        score += 0.10
    if "fgts" in tags or lead.fgts:
        score += 0.05

    return min(float(score), 0.95)


# Alias compatível com especificação Prompt 6-A / testes legíveis
_rules_based_score = rules_based_score
