"""Endpoint de heartbeat do corretor (usado pelo app em /api/v1/brokers/heartbeat)."""
from fastapi import APIRouter, Depends

from app.core.rbac import CurrentUser, get_db, require_permission
from app.services.roulette_service import RouletteService
from sqlalchemy.ext.asyncio import AsyncSession

router = APIRouter(prefix="/brokers", tags=["brokers"])


@router.post("/heartbeat", status_code=204)
async def broker_heartbeat(
    user: CurrentUser = Depends(require_permission("leads:read")),
    db: AsyncSession = Depends(get_db),
):
    """Atualiza o último heartbeat do corretor para a roleta."""
    svc = RouletteService(db)
    await svc.update_broker_heartbeat(user.tenant_id, user.user_id)
    return None
