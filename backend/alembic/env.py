"""Alembic env — usa config e metadata dos modelos. Migrations rodam com engine síncrono (psycopg2)."""
from logging.config import fileConfig

from alembic import context
from decouple import config as decouple_config
from sqlalchemy import create_engine, pool

from app.models.base import Base
from app.models.tenant import Tenant
from app.models.development import Development
from app.models.unit import Unit
from app.models.lead import Lead
from app.models.lead_interaction import LeadInteraction
from app.models.audit import AuditLog

config = context.config
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

target_metadata = Base.metadata


def get_sync_url() -> str:
    """URL de conexão síncrona para Alembic (psycopg2). DATABASE_URL pode ser async (asyncpg)."""
    url = decouple_config("DATABASE_URL")
    if "asyncpg" in url:
        return url.replace("postgresql+asyncpg://", "postgresql+psycopg2://", 1)
    if url.startswith("postgresql://") and "+" not in url.split("//")[0]:
        return url  # postgresql:// já usa psycopg2 por padrão no SQLAlchemy
    return url


def run_migrations_offline() -> None:
    url = get_sync_url()
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    connectable = create_engine(get_sync_url(), poolclass=pool.NullPool)
    with connectable.connect() as connection:
        context.configure(connection=connection, target_metadata=target_metadata)
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
