"""Rotas de upload/download local quando USE_LOCAL_STORAGE=True."""
from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import FileResponse

from app.core.config import settings
from app.services.storage_service import _local_base_path

router = APIRouter(prefix="/_local", tags=["local-storage"])


@router.put("/upload/{s3_key:path}")
async def local_upload(s3_key: str, request: Request) -> dict:
    """Recebe bytes e grava em LOCAL_STORAGE_PATH/s3_key."""
    if not settings.USE_LOCAL_STORAGE:
        raise HTTPException(status_code=404, detail="Local storage not enabled")
    body = await request.body()
    base = _local_base_path()
    full = base / s3_key
    full.parent.mkdir(parents=True, exist_ok=True)
    full.write_bytes(body)
    return {"ok": True, "key": s3_key}


@router.get("/download/{s3_key:path}")
async def local_download(s3_key: str):
    """Retorna arquivo em LOCAL_STORAGE_PATH/s3_key."""
    if not settings.USE_LOCAL_STORAGE:
        raise HTTPException(status_code=404, detail="Local storage not enabled")
    base = _local_base_path()
    full = base / s3_key
    if not full.exists() or not full.is_file():
        raise HTTPException(status_code=404, detail="File not found")
    return FileResponse(str(full), filename=full.name)
