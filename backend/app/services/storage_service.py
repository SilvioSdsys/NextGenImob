"""
Serviço de storage: S3 ou fallback local (USE_LOCAL_STORAGE).
Presigned put/get, upload_bytes, download_bytes, head_object.
"""
import logging
from pathlib import Path

from app.core.config import settings

logger = logging.getLogger(__name__)


def _local_base_path() -> Path:
    raw = settings.LOCAL_STORAGE_PATH or ""
    path = Path(raw) if raw else Path(__file__).resolve().parents[2] / "local_uploads"
    path.mkdir(parents=True, exist_ok=True)
    return path


def get_s3_client():
    """Cliente boto3 S3 (quando não está em modo local)."""
    import boto3
    return boto3.client(
        "s3",
        aws_access_key_id=settings.AWS_ACCESS_KEY_ID,
        aws_secret_access_key=settings.AWS_SECRET_ACCESS_KEY,
        region_name=settings.AWS_REGION,
    )


def generate_presigned_put_url(s3_key: str, expires_in: int) -> str:
    """URL para upload (PUT). Se USE_LOCAL_STORAGE, retorna URL do endpoint local."""
    if settings.USE_LOCAL_STORAGE:
        base = getattr(settings, "APP_BASE_URL", "http://localhost:8000")
        return f"{base.rstrip('/')}/api/v1/_local/upload/{s3_key}"
    s3 = get_s3_client()
    return s3.generate_presigned_url(
        "put_object",
        Params={
            "Bucket": settings.AWS_S3_BUCKET,
            "Key": s3_key,
            "ContentType": "application/octet-stream",
        },
        ExpiresIn=expires_in,
    )


def generate_presigned_get_url(s3_key: str, expires_in: int) -> str:
    """URL para leitura (GET). Se USE_LOCAL_STORAGE, retorna URL do endpoint local."""
    if settings.USE_LOCAL_STORAGE:
        base = getattr(settings, "APP_BASE_URL", "http://localhost:8000")
        return f"{base.rstrip('/')}/api/v1/_local/download/{s3_key}"
    s3 = get_s3_client()
    return s3.generate_presigned_url(
        "get_object",
        Params={"Bucket": settings.AWS_S3_BUCKET, "Key": s3_key},
        ExpiresIn=expires_in,
    )


def upload_bytes(s3_key: str, data: bytes, content_type: str = "application/octet-stream") -> None:
    """Grava bytes no S3 ou no diretório local."""
    if settings.USE_LOCAL_STORAGE:
        base = _local_base_path()
        full = base / s3_key
        full.parent.mkdir(parents=True, exist_ok=True)
        full.write_bytes(data)
        logger.debug("Local upload: %s (%s bytes)", s3_key, len(data))
        return
    s3 = get_s3_client()
    s3.put_object(
        Bucket=settings.AWS_S3_BUCKET,
        Key=s3_key,
        Body=data,
        ContentType=content_type,
    )


def download_bytes(s3_key: str) -> bytes:
    """Lê objeto do S3 ou do diretório local."""
    if settings.USE_LOCAL_STORAGE:
        base = _local_base_path()
        full = base / s3_key
        if not full.exists():
            raise FileNotFoundError(s3_key)
        return full.read_bytes()
    s3 = get_s3_client()
    obj = s3.get_object(Bucket=settings.AWS_S3_BUCKET, Key=s3_key)
    return obj["Body"].read()


def head_object(s3_key: str) -> bool:
    """Retorna True se o objeto existe."""
    if settings.USE_LOCAL_STORAGE:
        base = _local_base_path()
        return (base / s3_key).exists()
    try:
        s3 = get_s3_client()
        s3.head_object(Bucket=settings.AWS_S3_BUCKET, Key=s3_key)
        return True
    except Exception:
        return False
