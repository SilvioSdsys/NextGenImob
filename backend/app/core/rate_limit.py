"""
Rate limiting por development_id para o webhook (100 req/min por development).
Usa Redis para contador com TTL 60s; aplicado via dependência check_rate_limit.
"""
import logging

from fastapi import HTTPException, Request

from app.core.config import settings

logger = logging.getLogger(__name__)

RATE_LIMIT_WINDOW = 60
RATE_LIMIT_MAX = 100


def get_development_id_from_path(request: Request) -> str:
    """Chave do rate limit: development_id do path."""
    development_id = request.path_params.get("development_id", "unknown")
    return f"webhook:{development_id}"


def _redis():
    try:
        import redis
        return redis.from_url(settings.REDIS_URL, decode_responses=True)
    except Exception:
        return None


async def check_rate_limit(request: Request) -> None:
    """
    Verifica se development_id excedeu 100 req/min.
    Se exceder: 429 com {"error": "rate_limit_exceeded"} e log WARN.
    """
    development_id = request.path_params.get("development_id", "unknown")
    key = get_development_id_from_path(request)
    r = _redis()
    if not r:
        return
    try:
        pipe = r.pipeline()
        pipe.incr(key)
        pipe.ttl(key)
        results = pipe.execute()
        count = results[0]
        ttl = results[1]
        if ttl == -1:
            r.expire(key, RATE_LIMIT_WINDOW)
        if count > RATE_LIMIT_MAX:
            logger.warning(
                "webhook_rate_limit_exceeded",
                extra={
                    "ip_address": getattr(request.client, "host", None),
                    "endpoint": str(request.url.path),
                    "development_id": development_id,
                },
            )
            raise HTTPException(
                status_code=429,
                detail={"error": "rate_limit_exceeded"},
            )
    except Exception as e:
        if "429" in str(type(e).__name__) or "HTTPException" in str(type(e).__name__):
            raise
        logger.warning("rate_limit_check_error", extra={"error": str(e)})
