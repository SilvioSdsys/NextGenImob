"""Router CRUD de empreendimentos (developments)."""
from typing import List, Optional

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.core.rbac import CurrentUser, get_db, require_permission
from app.models.development import Development
from app.middleware.feature_access import (
    require_any_features,
    require_quota,
    require_write_access,
)
from app.schemas.inventory import (
    DevelopmentCreate,
    DevelopmentUpdate,
    DevelopmentResponse,
    UnitResponse,
)
from app.services import inventory_service
from app.services.storage_service import upload_bytes
from app.workers.inventory_tasks import import_units_from_excel

router = APIRouter(prefix="/developments", tags=["inventory"])


@router.get("/", response_model=List[DevelopmentResponse])
async def list_developments(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    status: Optional[str] = Query(None),
    city: Optional[str] = Query(None),
    user: CurrentUser = Depends(require_permission("inventory:read")),
    db: AsyncSession = Depends(get_db),
):
    items, total = await inventory_service.list_developments(
        db,
        page=page,
        page_size=page_size,
        status=status,
        city=city,
        tenant_id=user.tenant_id,
    )
    # Retorno simples sem paginação no schema (cliente pode usar page/page_size)
    return items


@router.post("/", response_model=DevelopmentResponse, status_code=201)
async def create_development(
    body: DevelopmentCreate,
    user: CurrentUser = Depends(require_permission("inventory:manage_price")),
    db: AsyncSession = Depends(get_db),
    _: None = Depends(require_any_features(["inventory", "inventory_basic"])),
    __: None = Depends(require_quota("developments")),
    ___: None = Depends(require_write_access()),
):
    return await inventory_service.create_development(db, body, tenant_id=user.tenant_id)


@router.get("/{development_id}", response_model=DevelopmentResponse)
async def get_development(
    development_id: int,
    user: CurrentUser = Depends(require_permission("inventory:read")),
    db: AsyncSession = Depends(get_db),
):
    dev = await inventory_service.get_development(
        db, development_id, tenant_id=user.tenant_id
    )
    if not dev:
        raise HTTPException(status_code=404, detail="Empreendimento não encontrado")
    return dev


@router.patch("/{development_id}", response_model=DevelopmentResponse)
async def update_development(
    development_id: int,
    body: DevelopmentUpdate,
    user: CurrentUser = Depends(require_permission("inventory:manage_price")),
    db: AsyncSession = Depends(get_db),
    _: None = Depends(require_write_access()),
):
    dev = await inventory_service.update_development(
        db, development_id, body, tenant_id=user.tenant_id
    )
    if not dev:
        raise HTTPException(status_code=404, detail="Empreendimento não encontrado")
    return dev


@router.get("/{development_id}/units", response_model=List[UnitResponse])
async def list_units_by_development(
    development_id: int,
    user: CurrentUser = Depends(require_permission("inventory:read")),
    db: AsyncSession = Depends(get_db),
):
    # Verificar que o development existe e pertence ao tenant
    dev = await inventory_service.get_development(
        db, development_id, tenant_id=user.tenant_id
    )
    if not dev:
        raise HTTPException(status_code=404, detail="Empreendimento não encontrado")
    units = await inventory_service.get_units_by_development(
        db, development_id, tenant_id=user.tenant_id
    )
    if len(units) > 500:
        return units[:500]
    return units


@router.post("/{development_id}/units/import")
async def import_units(
    development_id: int,
    file: UploadFile = File(...),
    user: CurrentUser = Depends(require_permission("inventory:manage_price")),
    db: AsyncSession = Depends(get_db),
):
    """
    Upload de planilha Excel (.xlsx) para importação de unidades em batch.
    Assíncrono: retorna task_id imediatamente. Progresso via WebSocket.
    """
    result = await db.execute(
        select(Development).where(
            Development.id == development_id,
            Development.tenant_id == user.tenant_id,
            Development.deleted_at.is_(None),
        )
    )
    dev = result.scalar_one_or_none()
    if not dev:
        raise HTTPException(status_code=404, detail={"error": "development_not_found"})

    filename = file.filename or ""
    if not filename.lower().endswith((".xlsx", ".xls")):
        raise HTTPException(
            status_code=422,
            detail={
                "error": "invalid_file_type",
                "message": "Apenas arquivos .xlsx são suportados.",
            },
        )

    file_bytes = await file.read()
    if len(file_bytes) > 10 * 1024 * 1024:
        raise HTTPException(
            status_code=422,
            detail={"error": "file_too_large", "max_mb": 10},
        )

    import uuid

    task_id = str(uuid.uuid4())
    s3_key = f"imports/{user.tenant_id}/{development_id}/{task_id}.xlsx"
    upload_bytes(
        s3_key,
        file_bytes,
        content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )

    import_units_from_excel.delay(task_id, development_id, user.tenant_id, s3_key)

    return {
        "task_id": task_id,
        "status": "queued",
        "message": "Importação iniciada. Acompanhe o progresso no espelho de vendas.",
        "ws_event_type": "import_progress",
    }
