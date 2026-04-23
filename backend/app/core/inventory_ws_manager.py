"""
ConnectionManager singleton para WebSocket de inventário.
Mantém conexões agrupadas por development_id e integra Redis Pub/Sub para broadcast multi-worker.
"""
import asyncio
import json
import logging
from typing import Dict, Set

from fastapi import WebSocket

logger = logging.getLogger(__name__)

# Redis asyncio: import condicional para não quebrar se redis não estiver instalado
try:
    import redis.asyncio as aioredis
except ImportError:
    aioredis = None  # type: ignore


class InventoryConnectionManager:
    """
    Singleton. Mantém conexões WebSocket ativas agrupadas por development_id.
    Integra Redis Pub/Sub para broadcast multi-worker.
    """

    def __init__(self) -> None:
        self._connections: Dict[int, Set[WebSocket]] = {}
        self._redis: "aioredis.Redis | None" = None
        self._pubsub_task: asyncio.Task | None = None

    async def startup(self, redis_url: str) -> None:
        """Chamar no lifespan do FastAPI (startup)."""
        if aioredis is None:
            logger.warning("redis.asyncio não disponível; WebSocket inventory sem broadcast entre workers")
            return
        self._redis = aioredis.from_url(redis_url, decode_responses=True)
        self._pubsub_task = asyncio.create_task(self._listen_redis())
        logger.info("InventoryConnectionManager: Redis Pub/Sub iniciado")

    async def shutdown(self) -> None:
        """Chamar no lifespan do FastAPI (shutdown)."""
        if self._pubsub_task:
            self._pubsub_task.cancel()
            try:
                await self._pubsub_task
            except asyncio.CancelledError:
                pass
        if self._redis:
            await self._redis.aclose()

    async def connect(self, development_id: int, websocket: WebSocket) -> None:
        await websocket.accept()
        if development_id not in self._connections:
            self._connections[development_id] = set()
        self._connections[development_id].add(websocket)
        logger.debug(
            "WS connect: development=%s, total=%s",
            development_id,
            len(self._connections[development_id]),
        )

    async def disconnect(self, development_id: int, websocket: WebSocket) -> None:
        if development_id in self._connections:
            self._connections[development_id].discard(websocket)
            if not self._connections[development_id]:
                del self._connections[development_id]

    async def broadcast(self, development_id: int, event: dict) -> None:
        """Broadcast local para todos os WebSockets conectados neste processo."""
        if development_id not in self._connections:
            return
        dead: Set[WebSocket] = set()
        payload = json.dumps(event, default=str)
        for ws in list(self._connections[development_id]):
            try:
                await ws.send_text(payload)
            except Exception:
                dead.add(ws)
        for ws in dead:
            await self.disconnect(development_id, ws)

    async def publish(self, development_id: int, event: dict) -> None:
        """
        Publica no Redis (outros workers) e sempre faz broadcast neste processo.
        Assim abas no mesmo worker atualizam na hora; o subscriber Redis pode
        duplicar o evento na mesma máquina (inofensivo para o React).
        """
        payload = json.dumps(event, default=str)
        event_obj = json.loads(payload)

        # O worker Celery não roda o lifespan do FastAPI, então _redis pode estar None.
        # Nesse caso, fazemos "lazy connect" apenas para publicar no Redis
        # (para que o processo da API receba via subscriber e atualize os WebSockets).
        if self._redis:
            try:
                await self._redis.publish(f"inventory:{development_id}", payload)
            except Exception as e:
                logger.exception("Redis publish error: %s", e)
        else:
            if aioredis is not None:
                try:
                    from app.core.config import settings

                    tmp_redis = aioredis.from_url(
                        settings.REDIS_URL, decode_responses=True
                    )
                    await tmp_redis.publish(f"inventory:{development_id}", payload)
                    await tmp_redis.aclose()
                except Exception as e:
                    logger.exception(
                        "Redis publish error (lazy connect no _redis): %s", e
                    )
        await self.broadcast(development_id, event_obj)

    async def _listen_redis(self) -> None:
        """Loop em background que escuta canais inventory:*."""
        if not self._redis:
            return
        pubsub = self._redis.pubsub()
        await pubsub.psubscribe("inventory:*")
        logger.info("Redis subscriber: inscrito em inventory:* (broadcast WS)")
        try:
            async for message in pubsub.listen():
                if message.get("type") != "pmessage":
                    continue
                channel = message.get("channel", "") or ""
                if isinstance(channel, bytes):
                    channel = channel.decode()
                try:
                    development_id = int(str(channel).split(":")[-1])
                except (IndexError, ValueError):
                    continue
                try:
                    event = json.loads(message["data"])
                except (KeyError, json.JSONDecodeError):
                    continue
                await self.broadcast(development_id, event)
        except asyncio.CancelledError:
            await pubsub.punsubscribe("inventory:*")
        except Exception as e:
            logger.error("Redis Pub/Sub error: %s", e)


inventory_manager = InventoryConnectionManager()
