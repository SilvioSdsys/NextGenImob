"""Testes de rate limit do webhook (por development_id)."""
import pytest
from unittest.mock import patch, MagicMock

from fastapi import HTTPException

from app.core.rate_limit import check_rate_limit, RATE_LIMIT_MAX, get_development_id_from_path


@pytest.fixture
def mock_request():
    req = MagicMock()
    req.path_params = {"development_id": "42"}
    req.url = MagicMock(path="/api/v1/leads/webhook/42")
    req.client = MagicMock(host="127.0.0.1")
    return req


def test_get_development_id_from_path():
    req = MagicMock()
    req.path_params = {"development_id": "99"}
    assert get_development_id_from_path(req) == "webhook:99"
    req.path_params = {}
    assert get_development_id_from_path(req) == "webhook:unknown"


@pytest.mark.asyncio
async def test_check_rate_limit_under_limit(mock_request):
    """Abaixo do limite → não levanta exceção."""
    with patch("app.core.rate_limit._redis") as mock_redis:
        if mock_redis.return_value is None:
            mock_redis.return_value = MagicMock()
        r = mock_redis.return_value
        r.pipeline.return_value.__enter__.return_value = r
        r.incr.return_value = None
        r.ttl.return_value = None
        r.expire.return_value = None
        r.pipeline.return_value.__exit__.return_value = None
        pipe = MagicMock()
        pipe.incr.return_value = pipe
        pipe.ttl.return_value = pipe
        pipe.execute.return_value = [50, 30]
        r.pipeline.return_value = pipe
        await check_rate_limit(mock_request)
        # Não deve levantar
        pipe.execute.assert_called()


@pytest.mark.asyncio
async def test_check_rate_limit_exceeded_raises_429(mock_request):
    """Acima do limite → HTTPException 429 com error rate_limit_exceeded."""
    with patch("app.core.rate_limit._redis") as mock_redis:
        r = MagicMock()
        pipe = MagicMock()
        pipe.incr.return_value = pipe
        pipe.ttl.return_value = pipe
        pipe.execute.return_value = [RATE_LIMIT_MAX + 1, 30]
        r.pipeline.return_value = pipe
        mock_redis.return_value = r
        with pytest.raises(HTTPException) as exc_info:
            await check_rate_limit(mock_request)
        assert exc_info.value.status_code == 429
        assert exc_info.value.detail.get("error") == "rate_limit_exceeded"


@pytest.mark.asyncio
async def test_check_rate_limit_redis_unavailable_no_raise(mock_request):
    """Redis indisponível → não quebra (não levanta 429)."""
    with patch("app.core.rate_limit._redis", return_value=None):
        await check_rate_limit(mock_request)
