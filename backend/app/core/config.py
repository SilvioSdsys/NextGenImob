"""Configurações da aplicação via python-decouple."""
import os
from functools import lru_cache
from typing import List

from decouple import Config, Csv, RepositoryEnv

# Sempre carregar backend/.env (evita pegar o .env da raiz, que tem nextgenimob-db para Docker)
_BACKEND_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
_ENV_FILE = os.path.join(_BACKEND_DIR, ".env")
_config = Config(RepositoryEnv(_ENV_FILE)) if os.path.exists(_ENV_FILE) else Config()


class Settings:
    """Settings carregadas de variáveis de ambiente."""

    # Database
    DATABASE_URL: str = _config("DATABASE_URL")
    DB_POOL_SIZE: int = _config("DB_POOL_SIZE", default=10, cast=int)
    DB_MAX_OVERFLOW: int = _config("DB_MAX_OVERFLOW", default=20, cast=int)

    # Redis / Celery
    REDIS_URL: str = _config("REDIS_URL")
    CELERY_BROKER_URL: str = _config("CELERY_BROKER_URL", default=_config("REDIS_URL"))
    CELERY_RESULT_BACKEND: str = _config("CELERY_RESULT_BACKEND", default=_config("REDIS_URL"))

    # GamConversao
    GAMCONVERSAO_PUBLIC_KEY: str = _config("GAMCONVERSAO_PUBLIC_KEY")
    GAMCONVERSAO_URL: str = _config("GAMCONVERSAO_URL", default="http://localhost:8001")
    GAMCONVERSAO_API_URL: str = _config("GAMCONVERSAO_API_URL")
    GAMCONVERSAO_ADMIN_TOKEN: str = _config("GAMCONVERSAO_ADMIN_TOKEN")

    # AWS / S3
    AWS_S3_BUCKET: str = _config("AWS_S3_BUCKET", default="")
    # Bucket explícito para áudio (Prompt 1-F C); se vazio, usa AWS_S3_BUCKET
    STORAGE_BUCKET: str = _config("STORAGE_BUCKET", default="")
    AWS_ACCESS_KEY_ID: str = _config("AWS_ACCESS_KEY_ID", default="")
    AWS_SECRET_ACCESS_KEY: str = _config("AWS_SECRET_ACCESS_KEY", default="")
    AWS_REGION: str = _config("AWS_REGION", default="us-east-1")
    # Storage local (sem AWS): presigned aponta para _local/upload e _local/download
    USE_LOCAL_STORAGE: bool = _config("USE_LOCAL_STORAGE", default=False, cast=lambda x: str(x).lower() in ("1", "true", "yes"))
    LOCAL_STORAGE_PATH: str = _config(
        "LOCAL_STORAGE_PATH",
        default=os.path.join(os.environ.get("TEMP", os.environ.get("TMP", "/tmp")), "nextgen-uploads"),
    )

    # Security
    ENCRYPTION_KEY: str = _config("ENCRYPTION_KEY")
    CORS_ORIGINS: List[str] = _config(
        "CORS_ORIGINS",
        default="http://localhost:5173,http://localhost:5174,http://localhost:3000",
        cast=Csv(),
    )

    # Environment
    ENVIRONMENT: str = _config("ENVIRONMENT", default="development")

    @property
    def CORS_ORIGINS_LIST(self) -> List[str]:
        """Lista de origens para CORSMiddleware (sempre lista, nunca string)."""
        if isinstance(self.CORS_ORIGINS, list):
            return [o.strip() for o in self.CORS_ORIGINS if o and str(o).strip()]
        return [s.strip() for s in str(self.CORS_ORIGINS).split(",") if s.strip()]

    # Expo Push Notifications
    EXPO_ACCESS_TOKEN: str = _config("EXPO_ACCESS_TOKEN", default="")

    # Z-API WhatsApp
    ZAPI_INSTANCE_ID: str = _config("ZAPI_INSTANCE_ID", default="")
    ZAPI_TOKEN: str = _config("ZAPI_TOKEN", default="")

    # Documentos / OCR (Prompt 3-A)
    GOOGLE_VISION_API_KEY: str = _config("GOOGLE_VISION_API_KEY", default="")
    APP_BASE_URL: str = _config("APP_BASE_URL", default="http://localhost:5173")
    UPLOAD_TOKEN_EXPIRY_DAYS: int = _config("UPLOAD_TOKEN_EXPIRY_DAYS", default=7, cast=int)
    S3_PRESIGNED_EXPIRY_SECONDS: int = _config("S3_PRESIGNED_EXPIRY_SECONDS", default=900, cast=int)
    S3_READ_PRESIGNED_EXPIRY_SECONDS: int = _config("S3_READ_PRESIGNED_EXPIRY_SECONDS", default=3600, cast=int)
    OCR_CONFIDENCE_THRESHOLD: float = _config("OCR_CONFIDENCE_THRESHOLD", default=0.70, cast=float)

    # Clicksign (Prompt 3-B) — vazio = modo mock
    CLICKSIGN_API_KEY: str = _config("CLICKSIGN_API_KEY", default="")
    CLICKSIGN_BASE_URL: str = _config("CLICKSIGN_BASE_URL", default="https://sandbox.clicksign.com")
    CLICKSIGN_WEBHOOK_SECRET: str = _config("CLICKSIGN_WEBHOOK_SECRET", default="")

    # Serasa (Prompt 3-B) — vazio = modo mock
    SERASA_API_KEY: str = _config("SERASA_API_KEY", default="")

    # Email SendGrid (Prompt 3-B) — vazio = mock
    SENDGRID_API_KEY: str = _config("SENDGRID_API_KEY", default="")
    # ERP webhook (Fase 3) — URL opcional
    ERP_WEBHOOK_URL: str = _config("ERP_WEBHOOK_URL", default="")

    # Billing (Prompt 0-C) — Stripe (vazio = modo mock)
    STRIPE_SECRET_KEY: str = _config("STRIPE_SECRET_KEY", default="")
    STRIPE_WEBHOOK_SECRET: str = _config("STRIPE_WEBHOOK_SECRET", default="")
    STRIPE_WEBHOOK_SIGNATURE_HEADER: str = _config(
        "STRIPE_WEBHOOK_SIGNATURE_HEADER", default="stripe-signature"
    )

    # OpenAI Whisper (Prompt 1-F Bloco C)
    OPENAI_API_KEY: str = _config("OPENAI_API_KEY", default="")

    @property
    def effective_storage_bucket(self) -> str:
        return (self.STORAGE_BUCKET or self.AWS_S3_BUCKET or "").strip()


@lru_cache
def get_settings() -> Settings:
    """Retorna instância cacheada de Settings (singleton)."""
    return Settings()


# Singleton — todos os módulos devem importar: from app.core.config import settings
settings = get_settings()
