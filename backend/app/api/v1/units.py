"""Router CRUD de unidades (units), histórico de preço, reserva e liberação."""
from typing import List

from fastapi import APIRouter, Depends, HTTPException, Query

from app.core.rbac import CurrentUser, get_db, require_permission
from app.schemas.inventory import (
    UnitResponse,
    UnitPriceUpdate,
    UnitPriceHistoryResponse,
)
from app.services import inventory_service
from app.services.reserve_service import reserve_unit, release_unit
from sqlalchemy.ext.asyncio import AsyncSession

router = APIRouter(prefix="/units", tags=["inventory"])


@router.get("/{unit_id}", response_model=UnitResponse)
async def get_unit(
    unit_id: int,
    user: CurrentUser = Depends(require_permission("inventory:read")),
    db: AsyncSession = Depends(get_db),
):
    unit = await inventory_service.get_unit(db, unit_id, tenant_id=user.tenant_id)
    if not unit:
        raise HTTPException(status_code=404, detail="Unidade não encontrada")
    return unit


@router.patch("/{unit_id}/price", response_model=UnitResponse)
async def update_unit_price(
    unit_id: int,
    body: UnitPriceUpdate,
    user: CurrentUser = Depends(require_permission("inventory:manage_price")),
    db: AsyncSession = Depends(get_db),
):
    unit = await inventory_service.update_unit_price(
        db, unit_id, body, user.user_id, tenant_id=user.tenant_id
    )
    if not unit:
        raise HTTPException(status_code=404, detail="Unidade não encontrada")
    return unit


@router.get("/{unit_id}/price-history", response_model=List[UnitPriceHistoryResponse])
async def get_unit_price_history(
    unit_id: int,
    limit: int = Query(50, ge=1, le=100),
    user: CurrentUser = Depends(require_permission("inventory:read")),
    db: AsyncSession = Depends(get_db),
):
    history = await inventory_service.get_unit_price_history(
        db, unit_id, limit=limit, tenant_id=user.tenant_id
    )
    return history


@router.patch("/{unit_id}/reserve", response_model=UnitResponse)
async def reserve(
    unit_id: int,
    user: CurrentUser = Depends(require_permission("inventory:reserve")),
    db: AsyncSession = Depends(get_db),
):
    """Reserva temporária com SELECT FOR UPDATE. Retorna 409 se já reservada."""
    unit = await reserve_unit(
        unit_id=unit_id,
        tenant_id=user.tenant_id,
        user_id=user.user_id,
        user_name=user.name,
        db=db,
    )
    return inventory_service._unit_to_response(unit)


@router.patch("/{unit_id}/release", response_model=UnitResponse)
async def release(
    unit_id: int,
    user: CurrentUser = Depends(require_permission("inventory:read")),
    db: AsyncSession = Depends(get_db),
):
    """Liberação manual. Corretor libera a própria; gerente com inventory:release libera qualquer."""
    unit = await release_unit(
        unit_id=unit_id,
        tenant_id=user.tenant_id,
        user_id=user.user_id,
        user_permissions=user.permissions,
        db=db,
    )
    return inventory_service._unit_to_response(unit)
