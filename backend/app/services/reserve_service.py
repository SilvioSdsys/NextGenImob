"""
Reserva atômica com SELECT FOR UPDATE.
Garante que apenas um corretor prevaleça ao reservar a mesma unidade.
"""
from datetime import datetime, timedelta, timezone
import logging

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.inventory_ws_manager import inventory_manager
from app.models.unit import Unit, UnitStatusEnum

logger = logging.getLogger(__name__)

RESERVATION_DURATION_HOURS = 2


async def reserve_unit(
    unit_id: int,
    tenant_id: int,
    user_id: int,
    user_name: str | None,
    db: AsyncSession,
) -> Unit:
    """
    Reserva atômica com SELECT FOR UPDATE.
    Retorna a Unit atualizada em caso de sucesso.
    Lança HTTPException 409 se já reservada ou vendida/bloqueada.
    """
    async with db.begin():
        result = await db.execute(
            select(Unit)
            .where(
                Unit.id == unit_id,
                Unit.tenant_id == tenant_id,
                Unit.deleted_at.is_(None),
            )
            .with_for_update()
        )
        unit = result.scalar_one_or_none()

        if not unit:
            raise HTTPException(status_code=404, detail="Unit not found")

        if unit.status != UnitStatusEnum.available:
            reserved_by_name = None
            if unit.reserved_by:
                reserved_by_name = user_name or f"Corretor #{unit.reserved_by}"

            raise HTTPException(
                status_code=409,
                detail={
                    "error": "already_reserved",
                    "current_status": unit.status.value if hasattr(unit.status, "value") else str(unit.status),
                    "reserved_by_name": reserved_by_name,
                    "expires_at": unit.reserved_until.isoformat() if unit.reserved_until else None,
                },
            )

        now = datetime.now(timezone.utc)
        unit.status = UnitStatusEnum.reserved
        unit.reserved_until = now + timedelta(hours=RESERVATION_DURATION_HOURS)
        unit.reserved_by = user_id
        unit.updated_by = user_id
        unit.updated_at = now

        await db.flush()
        await db.refresh(unit)

    display_name = user_name or f"Corretor #{user_id}"
    # Mesmo payload que price update / Celery: frontend só aplica em "unit_updated"
    await inventory_manager.publish(
        development_id=unit.development_id,
        event={
            "type": "unit_updated",
            "unit_id": unit.id,
            "development_id": unit.development_id,
            "new_status": "reserved",
            "reserved_until": unit.reserved_until.isoformat() if unit.reserved_until else None,
            "reserved_by_name": display_name,
            "current_price": str(unit.current_price),
        },
    )

    logger.info(
        "Unit reserved: unit_id=%s, user_id=%s, expires_at=%s",
        unit_id, user_id, unit.reserved_until,
    )
    return unit


async def release_unit(
    unit_id: int,
    tenant_id: int,
    user_id: int,
    user_permissions: list[str],
    db: AsyncSession,
) -> Unit:
    """
    Liberação manual da reserva.
    Corretor só pode liberar a própria; gerente/admin com inventory:release pode liberar qualquer.
    """
    async with db.begin():
        result = await db.execute(
            select(Unit)
            .where(
                Unit.id == unit_id,
                Unit.tenant_id == tenant_id,
                Unit.deleted_at.is_(None),
            )
            .with_for_update()
        )
        unit = result.scalar_one_or_none()

        if not unit:
            raise HTTPException(status_code=404, detail="Unit not found")

        if unit.status != UnitStatusEnum.reserved:
            raise HTTPException(
                status_code=422,
                detail={
                    "error": "unit_not_reserved",
                    "current_status": unit.status.value if hasattr(unit.status, "value") else str(unit.status),
                },
            )

        is_manager_or_admin = "inventory:release" in user_permissions
        is_owner = unit.reserved_by == user_id

        if not is_owner and not is_manager_or_admin:
            raise HTTPException(
                status_code=403,
                detail={"error": "not_reservation_owner"},
            )

        now = datetime.now(timezone.utc)
        unit.status = UnitStatusEnum.available
        unit.reserved_until = None
        unit.reserved_by = None
        unit.updated_by = user_id
        unit.updated_at = now

        await db.flush()
        await db.refresh(unit)

    await inventory_manager.publish(
        development_id=unit.development_id,
        event={
            "type": "unit_updated",
            "unit_id": unit.id,
            "development_id": unit.development_id,
            "new_status": "available",
            "reserved_until": None,
            "current_price": str(unit.current_price),
        },
    )
    return unit
