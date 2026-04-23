"""Testes unitários — Lead scoring preditivo (Prompt 6-A)."""

from __future__ import annotations

from unittest.mock import MagicMock

import pytest

from app.models.lead import LeadScoreLabelEnum
from app.services.lead_scoring_service import (
    FEATURE_KEYS,
    _rules_based_score,
    features_to_array,
    rules_based_score,
    score_to_temperature,
    train_model,
)


def test_temperature_thresholds():
    assert score_to_temperature(0.85) == LeadScoreLabelEnum.urgent
    assert score_to_temperature(0.65) == LeadScoreLabelEnum.hot
    assert score_to_temperature(0.40) == LeadScoreLabelEnum.warm
    assert score_to_temperature(0.20) == LeadScoreLabelEnum.cold


def test_features_to_array_shape():
    features = {k: 0.0 for k in FEATURE_KEYS}
    features.update(
        {
            "hours_to_first_response": 2.5,
            "interaction_count_7d": 3,
            "voice_notes_count": 1,
            "visit_scheduled": 1,
            "visit_completed": 0,
            "proposal_sent": 0,
            "source_encoded": 0.18,
            "days_in_pipeline": 7,
            "stage_encoded": 2,
            "development_conversion_rate": 0.18,
            "unit_price_range": 1,
            "has_fgts_tag": 1,
            "has_financing_preapproved": 0,
        }
    )
    arr = features_to_array(features)
    assert arr.shape == (1, 13)


def test_rules_based_score_alias_matches_public():
    assert _rules_based_score is rules_based_score


def test_rules_based_score_fallback_no_lead():
    """
    Score de regras retorna None quando lead não existe.
    MagicMock evita db_session SQLite + JSONB no metadata (audit_logs_imob).
    """
    mock_db = MagicMock()
    res = MagicMock()
    res.scalar_one_or_none.return_value = None
    mock_db.execute.return_value = res
    assert _rules_based_score(lead_id=999, db=mock_db) is None


def test_train_model_insufficient_data():
    """train_model levanta ValueError com < 50 leads terminais."""
    mock_db = MagicMock()
    res = MagicMock()
    res.scalars.return_value.all.return_value = []
    mock_db.execute.return_value = res
    with pytest.raises(ValueError, match="Dados insuficientes"):
        train_model(tenant_id=1, db=mock_db)


def test_train_model_five_leads_below_minimum():
    """Caminho do prompt: poucos leads terminais (< 50) → ValueError."""
    mock_db = MagicMock()
    res = MagicMock()
    res.scalars.return_value.all.return_value = [MagicMock()] * 5
    mock_db.execute.return_value = res
    with pytest.raises(ValueError, match="Dados insuficientes"):
        train_model(tenant_id=1, db=mock_db)
