"""Engine SQLAlchemy 2.0 — AsyncSession (FastAPI) + Session sync (Celery)."""
import contextvars
from collections.abc import AsyncGenerator
from typing import Generator

from sqlalchemy import create_engine
from sqlalchemy.event import listens_for
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import Session, sessionmaker, with_loader_criteria
from sqlalchemy.pool import QueuePool

from app.core.config import settings
from app.models.base import Base
from app.models.development import Development
from app.models.lead import Lead
from app.models.lead_interaction import LeadInteraction
from app.models.unit import Unit
from app.models.roulette import RouletteConfig, RouletteAssignment
from app.models.notification import Notification
from app.models.proposal import Proposal
from app.models.document import Document
from app.models.contract import Contract, Customer
from app.models.credit_check import CreditCheck
from app.models.erp import ERPSyncLog, TenantERPConfig
from app.models.financing import FinancingDocument, FinancingProcess, FinancingTimeline
from app.models.lgpd import ConsentLog, LGPDRequest

# ContextVar para tenant_id (preenchido a partir do JWT em deps.get_current_user)
tenant_id_ctx: contextvars.ContextVar[int | None] = contextvars.ContextVar("tenant_id", default=None)

# Modelos que possuem tenant_id e devem receber filtro automático
_TENANT_SCOPED_MODELS = (
    Development,
    Unit,
    Lead,
    LeadInteraction,
    RouletteConfig,
    RouletteAssignment,
    Notification,
    Proposal,
    Document,
    Contract,
    Customer,
    CreditCheck,
    TenantERPConfig,
    ERPSyncLog,
    FinancingProcess,
    FinancingDocument,
    FinancingTimeline,
    ConsentLog,
    LGPDRequest,
)


def get_tenant_id() -> int | None:
    """Retorna o tenant_id do contexto (JWT). Use em todas as queries de domínio."""
    return tenant_id_ctx.get()


def set_tenant_id(tenant_id: int | None) -> None:
    """Define o tenant_id no contexto (chamado após validar JWT)."""
    tenant_id_ctx.set(tenant_id)


@listens_for(Session, "do_orm_execute")
def _add_tenant_criteria(execute_state):
    """Aplica filtro tenant_id em todas as queries ORM dos modelos de domínio."""
    if execute_state.is_column_load or execute_state.is_relationship_load:
        return
    session = execute_state.session
    tenant_id = session.info.get("tenant_id") if session.info else None
    if tenant_id is None:
        return
    tid = tenant_id
    opts = [
        with_loader_criteria(model, lambda cls: cls.tenant_id == tid, include_aliases=True)
        for model in _TENANT_SCOPED_MODELS
    ]
    execute_state.statement = execute_state.statement.options(*opts)


# URL async: driver asyncpg (obrigatório para não bloquear event loop)
_async_url = settings.DATABASE_URL.replace("postgresql://", "postgresql+asyncpg://", 1).replace(
    "postgresql+psycopg2://", "postgresql+asyncpg://", 1
)

# Engine e sessão ASYNC (FastAPI) — pool_pre_ping + timeout para não travar se o banco não estiver pronto após restart
engine = create_async_engine(
    _async_url,
    pool_size=settings.DB_POOL_SIZE,
    max_overflow=settings.DB_MAX_OVERFLOW,
    pool_pre_ping=True,
    connect_args={"timeout": 5},
    echo=getattr(settings, "DEBUG", False),
)

AsyncSessionLocal = async_sessionmaker(
    engine,
    class_=AsyncSession,
    expire_on_commit=False,
    autocommit=False,
    autoflush=False,
)


async def get_db(
    current_user: object = None,
) -> AsyncGenerator[AsyncSession, None]:
    """
    Fornece uma AsyncSession. Define session.info["tenant_id"] para multi-tenancy.
    Quando current_user é passado (ex.: por get_db_with_user no rbac), usa user.tenant_id.
    """
    tenant_id = get_tenant_id()
    if current_user is not None and hasattr(current_user, "tenant_id"):
        tenant_id = getattr(current_user, "tenant_id") or tenant_id
    async with AsyncSessionLocal() as session:
        session.info["tenant_id"] = tenant_id
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise


async def get_db_public() -> AsyncGenerator[AsyncSession, None]:
    """
    Fornece AsyncSession para endpoints públicos (sem JWT).
    Usado em POST /documents/upload-url e POST /documents/{id}/confirm.
    """
    async with AsyncSessionLocal() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise


# URL síncrona para Celery (QueuePool exige driver síncrono; asyncpg não é compatível)
_sync_url = (
    settings.DATABASE_URL.replace("postgresql+asyncpg://", "postgresql+psycopg2://", 1).replace(
        "postgresql+psycopg://", "postgresql+psycopg2://", 1
    )
)

# Engine e sessão SYNC (Celery workers — tasks são síncronas)
sync_engine = create_engine(
    _sync_url,
    poolclass=QueuePool,
    pool_size=settings.DB_POOL_SIZE,
    max_overflow=settings.DB_MAX_OVERFLOW,
    pool_pre_ping=True,
)

SessionLocal = sessionmaker(
    autocommit=False,
    autoflush=False,
    bind=sync_engine,
    expire_on_commit=False,
)


def get_sync_db() -> Generator[Session, None, None]:
    """Para uso em Celery tasks (síncrono)."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


# Alias para compatibilidade com prompts/condições de integração.
# Celery tasks e outros módulos podem importar `sync_session_factory`
# esperando uma factory/callable que retorne uma Session síncrona.
sync_session_factory = SessionLocal
