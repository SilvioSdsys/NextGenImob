"""Testes da lógica de agendamento fora do horário."""
from datetime import datetime, time
from unittest.mock import MagicMock, patch
from zoneinfo import ZoneInfo

import pytest

from app.models.roulette import RouletteConfig
from app.workers.roulette_tasks import _schedule_for_next_working_hours


@pytest.fixture
def config():
    c = MagicMock(spec=RouletteConfig)
    c.working_hours_start = time(8, 0)
    c.working_hours_end = time(20, 0)
    c.weekend_active = False
    return c


def test_schedule_before_start_same_day(config):
    with patch("app.workers.roulette_tasks.datetime") as m_dt:
        m_dt.now.return_value = datetime(2026, 3, 12, 7, 59, tzinfo=ZoneInfo("America/Sao_Paulo"))
        with patch("app.workers.roulette_tasks.assign_lead_to_roulette") as m_task:
            _schedule_for_next_working_hours(1, config)
            m_task.apply_async.assert_called_once()
            call_kw = m_task.apply_async.call_args[1]
            assert "countdown" in call_kw
            assert call_kw["countdown"] >= 0
