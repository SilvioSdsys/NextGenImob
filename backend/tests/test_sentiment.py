"""Testes — análise de sentimento (Prompt 6-B)."""

from __future__ import annotations

from unittest.mock import MagicMock, patch

import pytest

from app.models.lead_interaction import InteractionTypeEnum
from app.services.sentiment_service import analyze_sentiment, should_alert_manager


def test_analyze_sentiment_mock_mode():
    with patch("app.services.sentiment_service.MOCK_MODE", True):
        result = analyze_sentiment("Olá, quero comprar um apartamento")
        assert result["sentiment"] == "neutral"
        assert 0.0 <= result["confidence"] <= 1.0


def test_should_alert_manager_very_negative():
    assert should_alert_manager("very_negative", 0.9, []) is True


def test_should_alert_manager_negative_low_confidence():
    assert should_alert_manager("negative", 0.4, []) is False


def test_should_alert_manager_desistencia_signal():
    assert should_alert_manager("neutral", 0.5, ["ameaca_desistencia"]) is True


def test_should_not_alert_positive():
    assert should_alert_manager("positive", 0.9, ["interesse_compra"]) is False


def test_analyze_sentiment_task_skips_stage_change():
    from app.workers.ai_tasks import analyze_sentiment_task

    mock_interaction = MagicMock()
    mock_interaction.channel = InteractionTypeEnum.stage_change
    mock_interaction.lead_id = 1
    mock_interaction.extra_metadata = None

    mock_db = MagicMock()

    def exec_side_effect(*_a, **_k):
        m = MagicMock()
        m.scalar_one_or_none.return_value = None
        return m

    call = {"n": 0}

    def exec_side_effect2(*_a, **_k):
        call["n"] += 1
        m = MagicMock()
        if call["n"] == 1:
            m.scalar_one_or_none.return_value = None
        else:
            m.scalar_one_or_none.return_value = mock_interaction
        return m

    mock_db.execute.side_effect = exec_side_effect2

    with patch("app.workers.ai_tasks.sync_session_factory") as mock_factory:
        mock_factory.return_value.__enter__ = MagicMock(return_value=mock_db)
        mock_factory.return_value.__exit__ = MagicMock(return_value=False)
        with patch("app.workers.ai_tasks.tenant_has_analytics_ai_sync", return_value=True):
            analyze_sentiment_task.run(1, 1)

    mock_db.add.assert_not_called()
