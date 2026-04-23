"""InventoryService: lógica de negócio para developments, units e cache Redis."""
import json
import logging
from decimal import Decimal
from typing import List, Optional

from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_tenant_id
from app.core.inventory_ws_manager import inventory_manager


def _effective_tenant_id(tenant_id: Optional[int]) -> Optional[int]:
    """
    Em rotas async, Depends(get_current_user) roda em thread pool: ContextVar
    não chega à task async. Sempre passe tenant_id do JWT (user.tenant_id) nas APIs.
    """
    if tenant_id is not None:
        return tenant_id
    return get_tenant_id()
from app.models.development import Development, DevelopmentLayoutType, DevelopmentStatusEnum
from app.models.unit import Unit, UnitStatusEnum, UnitTypeEnum
from app.models.inventory import UnitPriceHistory
from app.schemas.inventory import (
    DevelopmentCreate,
    DevelopmentUpdate,
    DevelopmentResponse,
    UnitResponse,
    UnitPriceUpdate,
    UnitPriceHistoryResponse,
)

logger = logging.getLogger(__name__)

CACHE_TTL = 30
CACHE_KEY = "inv:{tenant_id}:{development_id}:units"


def _unit_to_response(unit: Unit) -> UnitResponse:
    """Converte Unit para UnitResponse (type/status como string)."""
    return UnitResponse(
        id=unit.id,
        development_id=unit.development_id,
        floor=unit.floor,
        unit_number=unit.unit_number,
        block=unit.block,
        section=unit.section,
        category=unit.category or "apartment",
        type=unit.type.value if hasattr(unit.type, "value") else str(unit.type),
        area_m2=unit.area_m2,
        base_price=unit.base_price,
        current_price=unit.current_price,
        status=unit.status.value if hasattr(unit.status, "value") else str(unit.status),
        reserved_until=unit.reserved_until,
        reserved_by=unit.reserved_by,
        floor_plan_x=float(unit.floor_plan_x) if unit.floor_plan_x is not None else None,
        floor_plan_y=float(unit.floor_plan_y) if unit.floor_plan_y is not None else None,
        floor_plan_width=float(unit.floor_plan_width) if unit.floor_plan_width is not None else None,
        floor_plan_height=float(unit.floor_plan_height) if unit.floor_plan_height is not None else None,
    )


def _development_to_response(dev: Development, total_units: Optional[int] = None) -> DevelopmentResponse:
    total = total_units if total_units is not None else (dev.total_units or 0)
    return DevelopmentResponse(
        id=dev.id,
        name=dev.name,
        description=dev.description,
        address=dev.address,
        city=dev.city,
        state=dev.state,
        status=dev.status.value if hasattr(dev.status, "value") else str(dev.status),
        layout_type=getattr(dev, "layout_type", None) or "vertical",
        launch_date=dev.launch_date,
        delivery_date=dev.delivery_date,
        total_units=total,
        floor_plan_image_url=dev.floor_plan_image_url,
        cover_image_url=dev.cover_image_url,
        min_entry_percent=dev.min_entry_percent,
        max_discount_percent=dev.max_discount_percent,
        created_at=dev.created_at,
    )


async def _invalidate_units_cache(tenant_id: int, development_id: int) -> None:
    redis = getattr(inventory_manager, "_redis", None)
    if redis:
        try:
            key = CACHE_KEY.format(tenant_id=tenant_id, development_id=development_id)
            await redis.delete(key)
        except Exception as e:
            logger.warning("Cache invalidation failed: %s", e)


async def list_developments(
    db: AsyncSession,
    page: int = 1,
    page_size: int = 20,
    status: Optional[str] = None,
    city: Optional[str] = None,
    tenant_id: Optional[int] = None,
) -> tuple[List[DevelopmentResponse], int]:
    tenant_id = _effective_tenant_id(tenant_id)
    if not tenant_id:
        return [], 0

    q = select(Development).where(
        Development.tenant_id == tenant_id,
        Development.deleted_at.is_(None),
    )
    if status:
        q = q.where(Development.status == status)
    if city:
        q = q.where(Development.city.ilike(f"%{city}%"))

    count_q = select(func.count()).select_from(q.subquery())
    total = (await db.execute(count_q)).scalar() or 0

    q = q.offset((page - 1) * page_size).limit(page_size).order_by(Development.name)
    result = await db.execute(q)
    developments = result.scalars().all()

    # total_units: contar unidades não deletadas por development
    out: List[DevelopmentResponse] = []
    for dev in developments:
        cnt_q = select(func.count()).select_from(Unit).where(
            Unit.development_id == dev.id,
            Unit.deleted_at.is_(None),
        )
        cnt = (await db.execute(cnt_q)).scalar() or 0
        out.append(_development_to_response(dev, total_units=cnt))

    return out, total


async def create_development(
    db: AsyncSession, data: DevelopmentCreate, tenant_id: Optional[int] = None
) -> DevelopmentResponse:
    tenant_id = _effective_tenant_id(tenant_id)
    if not tenant_id:
        raise ValueError("tenant_id não definido")

    layout = (data.layout_type or "vertical").lower()
    if layout not in ("vertical", "horizontal", "mixed"):
        layout = DevelopmentLayoutType.vertical.value
    dev = Development(
        tenant_id=tenant_id,
        name=data.name,
        description=data.description,
        address=data.address,
        city=data.city,
        state=data.state,
        status=data.status,
        layout_type=layout,
        launch_date=data.launch_date,
        delivery_date=data.delivery_date,
        floor_plan_image_url=data.floor_plan_image_url,
        cover_image_url=data.cover_image_url,
        min_entry_percent=data.min_entry_percent,
        max_discount_percent=data.max_discount_percent,
    )
    db.add(dev)
    await db.flush()
    return _development_to_response(dev, total_units=0)


async def get_development(
    db: AsyncSession, development_id: int, tenant_id: Optional[int] = None
) -> Optional[DevelopmentResponse]:
    tenant_id = _effective_tenant_id(tenant_id)
    if not tenant_id:
        return None

    q = select(Development).where(
        Development.id == development_id,
        Development.tenant_id == tenant_id,
        Development.deleted_at.is_(None),
    )
    result = await db.execute(q)
    dev = result.scalar_one_or_none()
    if not dev:
        return None

    cnt_q = select(func.count()).select_from(Unit).where(
        Unit.development_id == dev.id,
        Unit.deleted_at.is_(None),
    )
    cnt = (await db.execute(cnt_q)).scalar() or 0
    return _development_to_response(dev, total_units=cnt)


async def update_development(
    db: AsyncSession,
    development_id: int,
    data: DevelopmentUpdate,
    tenant_id: Optional[int] = None,
) -> Optional[DevelopmentResponse]:
    tenant_id = _effective_tenant_id(tenant_id)
    if not tenant_id:
        return None

    q = select(Development).where(
        Development.id == development_id,
        Development.tenant_id == tenant_id,
        Development.deleted_at.is_(None),
    )
    result = await db.execute(q)
    dev = result.scalar_one_or_none()
    if not dev:
        return None

    update_data = data.model_dump(exclude_unset=True)
    for k, v in update_data.items():
        setattr(dev, k, v)
    await db.flush()
    cnt_q = select(func.count()).select_from(Unit).where(
        Unit.development_id == dev.id,
        Unit.deleted_at.is_(None),
    )
    cnt = (await db.execute(cnt_q)).scalar() or 0
    return _development_to_response(dev, total_units=cnt)


async def get_units_by_development(
    db: AsyncSession,
    development_id: int,
    use_cache: bool = True,
    tenant_id: Optional[int] = None,
) -> List[UnitResponse]:
    tenant_id = _effective_tenant_id(tenant_id)
    if not tenant_id:
        return []

    redis = getattr(inventory_manager, "_redis", None)
    cache_key = CACHE_KEY.format(tenant_id=tenant_id, development_id=development_id)

    if use_cache and redis:
        try:
            raw = await redis.get(cache_key)
            if raw:
                data = json.loads(raw)
                return [UnitResponse.model_validate(u) for u in data]
        except Exception as e:
            logger.debug("Cache get failed: %s", e)

    q = select(Unit).where(
        Unit.development_id == development_id,
        Unit.tenant_id == tenant_id,
        Unit.deleted_at.is_(None),
    ).order_by(Unit.floor, Unit.unit_number)
    result = await db.execute(q)
    units = result.scalars().all()

    out = [_unit_to_response(u) for u in units]

    if redis and len(out) <= 500:
        try:
            await redis.setex(
                cache_key,
                CACHE_TTL,
                json.dumps([u.model_dump(mode="json") for u in out], default=str),
            )
        except Exception as e:
            logger.debug("Cache set failed: %s", e)

    return out


async def get_unit(
    db: AsyncSession, unit_id: int, tenant_id: Optional[int] = None
) -> Optional[UnitResponse]:
    tenant_id = _effective_tenant_id(tenant_id)
    if not tenant_id:
        return None

    q = select(Unit).where(
        Unit.id == unit_id,
        Unit.tenant_id == tenant_id,
        Unit.deleted_at.is_(None),
    )
    result = await db.execute(q)
    unit = result.scalar_one_or_none()
    if not unit:
        return None
    return _unit_to_response(unit)


async def update_unit_price(
    db: AsyncSession,
    unit_id: int,
    data: UnitPriceUpdate,
    user_id: int,
    tenant_id: Optional[int] = None,
) -> Optional[UnitResponse]:
    tenant_id = _effective_tenant_id(tenant_id)
    if not tenant_id:
        return None

    q = select(Unit).where(
        Unit.id == unit_id,
        Unit.tenant_id == tenant_id,
        Unit.deleted_at.is_(None),
    )
    result = await db.execute(q)
    unit = result.scalar_one_or_none()
    if not unit:
        return None

    old_price = unit.current_price
    new_price = data.new_price
    if new_price == old_price:
        return _unit_to_response(unit)

    # 1) Inserir histórico (imutável)
    history = UnitPriceHistory(
        unit_id=unit.id,
        tenant_id=tenant_id,
        old_price=old_price,
        new_price=new_price,
        change_reason=data.change_reason,
        changed_by=user_id,
    )
    db.add(history)
    await db.flush()

    # 2) Atualizar preço da unidade
    unit.current_price = new_price
    await db.flush()

    # 3) Invalidar cache e publicar evento WS
    await _invalidate_units_cache(tenant_id, unit.development_id)
    await inventory_manager.publish(
        unit.development_id,
        {
            "type": "unit_updated",
            "unit_id": unit.id,
            "development_id": unit.development_id,
            "new_status": unit.status.value if hasattr(unit.status, "value") else str(unit.status),
            "reserved_until": unit.reserved_until.isoformat() if unit.reserved_until else None,
            "current_price": str(unit.current_price),
        },
    )

    return _unit_to_response(unit)


async def get_unit_price_history(
    db: AsyncSession,
    unit_id: int,
    limit: int = 50,
    tenant_id: Optional[int] = None,
) -> List[UnitPriceHistoryResponse]:
    tenant_id = _effective_tenant_id(tenant_id)
    if not tenant_id:
        return []

    q = (
        select(UnitPriceHistory)
        .where(
            UnitPriceHistory.unit_id == unit_id,
            UnitPriceHistory.tenant_id == tenant_id,
        )
        .order_by(UnitPriceHistory.changed_at.desc())
        .limit(limit)
    )
    result = await db.execute(q)
    rows = result.scalars().all()
    return [
        UnitPriceHistoryResponse(
            id=r.id,
            old_price=r.old_price,
            new_price=r.new_price,
            change_reason=r.change_reason,
            changed_by=r.changed_by,
            changed_at=r.changed_at,
        )
        for r in rows
    ]
