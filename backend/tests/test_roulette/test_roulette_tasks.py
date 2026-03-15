"""Testes das tasks Celery da roleta (com eager ou mocks)."""
from unittest.mock import MagicMock, patch

import pytest

from app.workers.roulette_tasks import (
    assign_lead_to_roulette,
    check_assignment_timeout,
    _handle_no_roulette_config,
    _handle_all_brokers_exhausted,
)


def test_handle_no_roulette_config_creates_notification():
    with patch("app.workers.roulette_tasks._get_db") as m_get_db:
        db = MagicMock()
        m_get_db.return_value = db
        lead = MagicMock()
        lead.id = 1
        lead.tenant_id = 1
        lead.development_interest_id = 10
        db.execute.return_value.scalar_one_or_none.return_value = lead
        _handle_no_roulette_config(1)
        db.add.assert_called()
        db.commit.assert_called_once()


def test_handle_all_brokers_exhausted_creates_notification():
    with patch("app.workers.roulette_tasks._get_db") as m_get_db:
        db = MagicMock()
        m_get_db.return_value = db
        lead = MagicMock()
        lead.id = 1
        lead.tenant_id = 1
        db.execute.return_value.scalar_one_or_none.return_value = lead
        _handle_all_brokers_exhausted(1, [101, 102])
        db.add.assert_called()
        db.commit.assert_called_once()
