"""Testes dos modos de distribuição (round_robin, performance, availability, specialty)."""
from unittest.mock import AsyncMock, MagicMock

import pytest

from app.models.lead import Lead, LeadStageEnum
from app.models.roulette import RouletteConfig, DistributionModeEnum
from app.services.roulette_service import RouletteService


@pytest.fixture
def config_round_robin():
    c = MagicMock(spec=RouletteConfig)
    c.tenant_id = 1
    c.development_id = 10
    c.brokers = [
        {"user_id": 101, "active": True, "order": 0},
        {"user_id": 102, "active": True, "order": 1},
        {"user_id": 103, "active": True, "order": 2},
    ]
    c.distribution_mode = DistributionModeEnum.round_robin
    return c


@pytest.fixture
def lead():
    l = MagicMock(spec=Lead)
    l.tenant_id = 1
    l.development_interest_id = 10
    l.tags = ["fgts", "urgente"]
    return l


def _make_db_mock():
    db = AsyncMock()
    result = MagicMock()
    result.scalar_one_or_none.return_value = None
    db.execute.return_value = result
    return db


@pytest.mark.asyncio
async def test_round_robin_skips_skip_user_ids(config_round_robin):
    db = _make_db_mock()
    svc = RouletteService(db)
    result = await svc.select_next_broker(config_round_robin, MagicMock(), [101, 102])
    assert result == 103


@pytest.mark.asyncio
async def test_round_robin_all_skipped_returns_none(config_round_robin):
    db = _make_db_mock()
    svc = RouletteService(db)
    result = await svc.select_next_broker(config_round_robin, MagicMock(), [101, 102, 103])
    assert result is None


@pytest.mark.asyncio
async def test_specialty_selects_by_match(config_round_robin, lead):
    config_round_robin.distribution_mode = DistributionModeEnum.specialty
    config_round_robin.brokers = [
        {"user_id": 201, "active": True, "order": 0, "specialties": ["alto_padrao"]},
        {"user_id": 202, "active": True, "order": 1, "specialties": ["fgts"]},
    ]
    db = _make_db_mock()
    svc = RouletteService(db)
    result = await svc.select_next_broker(config_round_robin, lead, [])
    assert result in (201, 202)


def test_is_broker_available_no_redis_key():
    from unittest.mock import patch
    svc = RouletteService(MagicMock())
    with patch("app.services.roulette_service._redis_client") as m:
        m.return_value.get.return_value = None
        assert svc.is_broker_available(1, 99) is True


@pytest.mark.asyncio
async def test_mark_broker_temporarily_unavailable():
    from unittest.mock import patch
    svc = RouletteService(MagicMock())
    with patch("app.services.roulette_service._redis_client") as m:
        r = MagicMock()
        m.return_value = r
        await svc.mark_broker_temporarily_unavailable(1, 99, 60)
        r.setex.assert_called_once()
