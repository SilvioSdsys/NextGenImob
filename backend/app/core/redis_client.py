"""
Redis singleton (async) para evitar criar conexão nova por request.
Usado principalmente para rate limiting em endpoints públicos.
"""

from __future__ import annotations

import asyncio
from typing import Optional

import redis.asyncio as aioredis

from app.core.config import settings

_redis: Optional["aioredis.Redis"] = None
_lock = asyncio.Lock()


async def aclose_redis_pool() -> None:
    """Encerra o singleton no event loop atual (shutdown FastAPI / fim de teste async)."""
    global _redis
    if _redis is None:
        return
    try:
        await _redis.aclose()
    except Exception:
        pass
    finally:
        _redis = None


def reset_redis_pool_sync() -> None:
    """
    Encerra o cliente async com um loop temporário (fim da sessão pytest).

    Evita ``RuntimeError: Event loop is closed`` no ``__del__`` das conexões
    redis.asyncio quando o pytest-asyncio já encerrou o loop do teste.
    """
    global _redis, _lock
    client = _redis
    _redis = None
    try:
        _lock = asyncio.Lock()
    except RuntimeError:
        pass
    if client is None:
        return

    async def _close() -> None:
        try:
            await client.aclose()
        except Exception:
            pass

    try:
        asyncio.run(_close())
    except RuntimeError:
        # loop já em uso (raro no pytest_sessionfinish)
        pass
    except Exception:
        pass


async def get_redis() -> "aioredis.Redis":
    global _redis
    if _redis is not None:
        return _redis

    async with _lock:
        if _redis is not None:
            return _redis
        # decode_responses=True para retornar str (não bytes)
        _redis = aioredis.from_url(settings.REDIS_URL, decode_responses=True)
        return _redis

