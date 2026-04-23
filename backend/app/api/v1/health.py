"""GET /health — sem autenticação."""

# TODO: Vol. 6, Seção 3.1 — health check deve verificar em paralelo via asyncio.gather():
# - PostgreSQL: SELECT 1
# - Redis: PING
# - Celery: inspect.ping() com timeout de 2s
# - Filas: verificar tamanho das filas críticas
# Implementar quando configurar monitoramento de produção.

import logging
import time
from datetime import datetime, timezone
from typing import Any

import httpx
from fastapi import APIRouter, Response
from sqlalchemy import text

from app.core.config import settings
from app.core.database import engine
from app.schemas.health import HealthResponse, ServiceStatus

router = APIRouter(tags=["health"])
logger = logging.getLogger(__name__)
VERSION = "0.1.0"


async def _check_db() -> tuple[str, float]:
    """Usa o engine async diretamente; não depende do get_db."""
    try:
        start = time.perf_counter()
        async with engine.connect() as conn:
            await conn.execute(text("SELECT 1"))
        latency_ms = (time.perf_counter() - start) * 1000
        return ("ok", round(latency_ms, 2))
    except Exception as e:
        logger.error("Health check DB error: %s", e)
        return ("error", 0.0)


def _check_redis() -> tuple[str, float]:
    try:
        import redis
        r = redis.from_url(settings.REDIS_URL)
        start = time.perf_counter()
        r.ping()
        latency_ms = (time.perf_counter() - start) * 1000
        return ("ok", round(latency_ms, 2))
    except Exception:
        return ("error", 0.0)


def _check_gamconversao() -> tuple[str, float]:
    try:
        url = f"{settings.GAMCONVERSAO_API_URL.rstrip('/')}/health"
        start = time.perf_counter()
        with httpx.Client(timeout=3.0) as client:
            resp = client.get(url)
            resp.raise_for_status()
        latency_ms = (time.perf_counter() - start) * 1000
        return ("ok", round(latency_ms, 2))
    except Exception:
        return ("error", 0.0)


def _check_storage() -> tuple[str, float]:
    try:
        if not settings.AWS_S3_BUCKET or not settings.AWS_ACCESS_KEY_ID:
            return ("error", 0.0)
        import boto3
        start = time.perf_counter()
        client = boto3.client(
            "s3",
            region_name=settings.AWS_REGION,
            aws_access_key_id=settings.AWS_ACCESS_KEY_ID,
            aws_secret_access_key=settings.AWS_SECRET_ACCESS_KEY,
        )
        client.list_objects_v2(Bucket=settings.AWS_S3_BUCKET, MaxKeys=1)
        latency_ms = (time.perf_counter() - start) * 1000
        return ("ok", round(latency_ms, 2))
    except Exception:
        return ("error", 0.0)


@router.get("/health", response_model=HealthResponse)
async def health(response: Response) -> HealthResponse:
    """
    Health check: database, redis, gamconversao, storage.
    Resposta em < 500ms. 200 se healthy/degraded, 503 se unhealthy.
    """
    services: dict[str, Any] = {}

    db_status, db_latency = await _check_db()
    services["database"] = ServiceStatus(status=db_status, latency_ms=db_latency)

    redis_status, redis_latency = _check_redis()
    services["redis"] = ServiceStatus(status=redis_status, latency_ms=redis_latency)

    gc_status, gc_latency = _check_gamconversao()
    services["gamconversao"] = ServiceStatus(status=gc_status, latency_ms=gc_latency)

    storage_status, storage_latency = _check_storage()
    services["storage"] = ServiceStatus(status=storage_status, latency_ms=storage_latency)

    ok_count = sum(1 for s in services.values() if s.status == "ok")
    if ok_count == len(services):
        status = "healthy"
    elif ok_count >= 1:
        status = "degraded"
    else:
        status = "unhealthy"

    result = HealthResponse(
        status=status,
        version=VERSION,
        timestamp=datetime.now(timezone.utc),
        services=services,
    )
    if status == "unhealthy":
        response.status_code = 503
    return result
