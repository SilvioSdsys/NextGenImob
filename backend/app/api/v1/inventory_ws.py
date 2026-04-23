"""WebSocket de inventário em tempo real.

Rotas:
  - /api/v1/ws/inventory/{development_id} (via api_router)
  - /ws/inventory/{development_id} (alias em main.py — compatível com VITE_WS_URL=ws://host:8000)
"""
import logging

from fastapi import APIRouter, WebSocket, WebSocketDisconnect, Query
from sqlalchemy import text

from app.core.security import decode_and_validate_token
from app.core.inventory_ws_manager import inventory_manager
from app.core.database import AsyncSessionLocal

router = APIRouter(tags=["websocket"])
logger = logging.getLogger(__name__)

_WS_PERMS = frozenset(
    ("inventory:read", "inventory:reserve", "inventory:manage_price")
)


async def handle_inventory_websocket(
    websocket: WebSocket,
    development_id: int,
    token: str,
) -> None:
    """Lógica compartilhada (usada em /api/v1/ws/... e /ws/...)."""
    try:
        token_data = decode_and_validate_token(token)
        tenant_id = token_data.tenant_id
        user_id = token_data.user_id
        permissions = set(token_data.permissions or [])
        if not (permissions & _WS_PERMS):
            logger.warning(
                "WS inventory 4403: user=%s sem permissão de inventário (perms=%s)",
                user_id,
                list(permissions)[:15],
            )
            await websocket.close(
                code=4403,
                reason="Forbidden: inventory:read, reserve ou manage_price necessário",
            )
            return
    except Exception as e:
        logger.debug("WS inventory 4401: token inválido: %s", e)
        await websocket.close(code=4401, reason="Unauthorized")
        return

    async with AsyncSessionLocal() as db:
        r = await db.execute(
            text(
                """
                SELECT 1 FROM developments
                WHERE id = :did AND tenant_id = :tid AND deleted_at IS NULL
                LIMIT 1
                """
            ),
            {"did": development_id, "tid": tenant_id},
        )
        if r.first() is None:
            logger.warning(
                "WS inventory 4404: development_id=%s não existe ou tenant_id=%s",
                development_id,
                tenant_id,
            )
            await websocket.close(code=4404, reason="Development not found")
            return

    await inventory_manager.connect(development_id, websocket)
    logger.info("WS inventory connected: user=%s, development=%s", user_id, development_id)
    try:
        while True:
            data = await websocket.receive_text()
            if data.strip() == '{"type":"ping"}':
                await websocket.send_text('{"type":"pong"}')
    except WebSocketDisconnect:
        await inventory_manager.disconnect(development_id, websocket)
        logger.info(
            "WS inventory disconnected: user=%s, development=%s", user_id, development_id
        )


@router.websocket("/ws/inventory/{development_id}")
async def inventory_websocket(
    websocket: WebSocket,
    development_id: int,
    token: str = Query(..., description="JWT RS256 do GamConversao"),
):
    await handle_inventory_websocket(websocket, development_id, token)
