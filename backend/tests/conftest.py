"""Pytest fixtures para testes do backend."""
import asyncio
import os
from contextlib import contextmanager
from unittest.mock import patch

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy import create_engine
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.rbac import get_db
from app.core.security import TokenData
from app.models.base import Base

# Garantir que todos os modelos estejam registrados em Base.metadata
import app.models.development  # noqa: F401
import app.models.unit  # noqa: F401
import app.models.proposal  # noqa: F401
import app.models.document  # noqa: F401
import app.models.inventory  # noqa: F401
import app.models.lead  # noqa: F401
import app.models.visit  # noqa: F401 - tabela visits em testes de API (agenda)

# asyncpg no Windows é mais estável com SelectorEventLoop nos testes.
if os.name == "nt":
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())


# ─── Fixtures síncronas (existentes) ─────────────────────────────────────────

@pytest.fixture(scope="function")
def test_tenant():
    """Tenant de teste (id=1) para isolamento."""
    return {"id": 1, "name": "Test Tenant"}


@pytest.fixture(scope="function")
def db_session(test_tenant):
    """Sessão SQLAlchemy síncrona em memória para testes que não usam API."""
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    Session = sessionmaker(bind=engine)
    session = Session()
    try:
        yield session
    finally:
        session.close()
        Base.metadata.drop_all(engine)
        engine.dispose()


# ─── Banco async para testes de API (Prompt 2-B) ────────────────────────────

TEST_DATABASE_URL = os.environ.get(
    "TEST_DATABASE_URL",
    "sqlite+aiosqlite:///:memory:",
)

# Testes de API (reserva, propostas) usam modelos com JSONB/ENUM.
# PostgreSQL é necessário para criar o schema e executar a suite completa.
REQUIRE_PG_FOR_ASYNC = "sqlite" in TEST_DATABASE_URL


@pytest_asyncio.fixture(scope="function")
async def async_db_session():
    """
    Sessão async isolada por teste.

    Requer PostgreSQL (JSONB/ENUM).
    Com SQLite, a fixture faz skip; use TEST_DATABASE_URL com PostgreSQL para rodar.
    """
    if REQUIRE_PG_FOR_ASYNC:
        pytest.skip(
            "Testes de API (reserva/propostas) exigem PostgreSQL. "
            "Defina TEST_DATABASE_URL=postgresql+asyncpg://..."
        )
    engine = create_async_engine(
        TEST_DATABASE_URL,
        echo=False,
        connect_args={"check_same_thread": False} if "sqlite" in TEST_DATABASE_URL else {},
    )
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    session_factory = async_sessionmaker(
        engine,
        class_=AsyncSession,
        expire_on_commit=False,
        autoflush=False,
    )

    async with session_factory() as session:
        yield session
        await session.rollback()

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
    await engine.dispose()


@pytest_asyncio.fixture(scope="function")
async def client(async_db_session: AsyncSession):
    """
    TestClient HTTP com banco de teste injetado via override de get_db.
    """
    from app.main import app
    from app.core.database import get_db as core_get_db

    async def override_get_db():
        async_db_session.info["tenant_id"] = 1
        yield async_db_session

    # Alguns endpoints dependem de app.core.rbac.get_db e outros de app.core.database.get_db.
    # Sobrescrevemos ambos para evitar conexões fora da sessão/loop do teste.
    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[core_get_db] = override_get_db

    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://test",
    ) as ac:
        yield ac

    app.dependency_overrides.clear()


# ─── Helpers de autenticação ─────────────────────────────────────────────────

def make_jwt_payload(
    user_id: int = 1,
    tenant_id: int = 1,
    role: str = "corretor",
    permissions: list[str] | None = None,
    name: str = "Corretor Teste",
) -> dict:
    """
    Constrói um payload para injetar nos testes (usado pelo mock de decode_and_validate_token).
    """
    default_perms = {
        "corretor": ["inventory:read", "inventory:reserve", "proposals:create", "proposals:read"],
        "manager": [
            "inventory:read", "inventory:reserve", "inventory:release",
            "inventory:manage_price", "proposals:create", "proposals:read",
            "proposals:approve", "proposals:reject",
        ],
        "admin": [
            "inventory:read", "inventory:reserve", "inventory:release",
            "inventory:manage_price", "proposals:create", "proposals:read",
            "proposals:approve", "proposals:reject",
        ],
    }
    return {
        "sub": str(user_id),
        "tenant_id": tenant_id,
        "user_id": user_id,
        "name": name,
        "role": role,
        "permissions": permissions or default_perms.get(role, []),
        "team_id": None,
    }


def auth_headers(payload: dict) -> dict:
    """Headers HTTP com token fake (o mock de decode_and_validate_token deve estar ativo)."""
    return {"Authorization": "Bearer test-token-fake"}


@pytest.fixture
def make_auth_mock():
    """
    Context manager para mockar a autenticação JWT.
    Patcheia app.core.security.decode_and_validate_token para retornar TokenData.
    """

    @contextmanager
    def _make(
        user_id: int = 1,
        tenant_id: int = 1,
        role: str = "corretor",
        permissions: list[str] | None = None,
        name: str = "Corretor Teste",
    ):
        payload = make_jwt_payload(
            user_id=user_id,
            tenant_id=tenant_id,
            role=role,
            permissions=permissions,
            name=name,
        )
        token_data = TokenData(
            sub=payload["sub"],
            tenant_id=payload["tenant_id"],
            user_id=payload["user_id"],
            permissions=payload["permissions"],
            role=payload["role"],
            team_id=payload.get("team_id"),
            name=payload.get("name"),
        )
        with patch(
            "app.core.security.decode_and_validate_token",
            return_value=token_data,
        ), patch(
            "app.core.rbac.decode_and_validate_token",
            return_value=token_data,
        ):
            yield payload

    return _make


# ─── Fixtures de dados (async) ───────────────────────────────────────────────

@pytest_asyncio.fixture
async def development(async_db_session: AsyncSession):
    """Empreendimento de teste no tenant_id=1."""
    from app.models.development import Development, DevelopmentStatusEnum
    from decimal import Decimal

    dev = Development(
        tenant_id=1,
        name="Residencial Aurora",
        address="Rua Teste, 100",
        city="Sorocaba",
        state="SP",
        status=DevelopmentStatusEnum.launched,
        total_units=10,
        min_entry_percent=Decimal("20.00"),
        max_discount_percent=Decimal("5.00"),
        created_by=1,
    )
    async_db_session.add(dev)
    await async_db_session.commit()
    await async_db_session.refresh(dev)
    return dev


@pytest_asyncio.fixture
async def available_unit(async_db_session: AsyncSession, development):
    """Unidade disponível para testes de reserva."""
    from app.models.unit import Unit, UnitStatusEnum, UnitTypeEnum
    from decimal import Decimal

    unit = Unit(
        tenant_id=1,
        development_id=development.id,
        floor=3,
        unit_number="302",
        type=UnitTypeEnum.two_br,
        area_m2=Decimal("75.50"),
        base_price=Decimal("750000.00"),
        current_price=Decimal("750000.00"),
        status=UnitStatusEnum.available,
        floor_plan_x=100,
        floor_plan_y=150,
        floor_plan_width=40,
        floor_plan_height=30,
        created_by=1,
    )
    async_db_session.add(unit)
    await async_db_session.commit()
    await async_db_session.refresh(unit)
    return unit


@pytest_asyncio.fixture
async def reserved_unit(async_db_session: AsyncSession, development):
    """Unidade já reservada (por user_id=99)."""
    from app.models.unit import Unit, UnitStatusEnum, UnitTypeEnum
    from decimal import Decimal
    from datetime import datetime, timedelta, timezone

    unit = Unit(
        tenant_id=1,
        development_id=development.id,
        floor=4,
        unit_number="401",
        type=UnitTypeEnum.three_br,
        area_m2=Decimal("95.00"),
        base_price=Decimal("950000.00"),
        current_price=Decimal("950000.00"),
        status=UnitStatusEnum.reserved,
        reserved_by=99,
        reserved_until=datetime.now(timezone.utc) + timedelta(hours=2),
        created_by=1,
    )
    async_db_session.add(unit)
    await async_db_session.commit()
    await async_db_session.refresh(unit)
    return unit


# ─── Fixtures de dados (Prompt 3-A — Documentos + OCR) ─────────────────────

@pytest_asyncio.fixture
async def lead_fixture(async_db_session: AsyncSession):
    """Lead de teste para vincular documentos."""
    from app.models.lead import Lead
    from sqlalchemy import select
    from app.models.billing import (
        CreditWallet,
        CreditTypeEnum,
        SubscriptionPlan,
        SubscriptionStatusEnum,
        TenantSubscription,
    )
    from app.models.tenant import Tenant
    from datetime import datetime, timedelta, timezone

    # Seed mínimo de billing para endpoints que passam a exigir feature/quota/créditos.
    # (A seed idempotente aqui evita quebrar testes do Prompt 3-A.)
    existing_tenant = await async_db_session.execute(select(Tenant).where(Tenant.id == 1))
    if existing_tenant.scalar_one_or_none() is None:
        async_db_session.add(
            Tenant(id=1, name="Test Tenant", slug="test-tenant", plan=None, is_active=True)
        )

    existing_plan = await async_db_session.execute(
        select(SubscriptionPlan).where(SubscriptionPlan.name == "Professional")
    )
    plan = existing_plan.scalar_one_or_none()
    if plan is None:
        plan = SubscriptionPlan(
            name="Professional",
            price_monthly_brl=897.00,
            max_leads_per_month=-1,
            max_active_users=15,
            max_developments=5,
            features_enabled=["lead_engine", "inventory", "digital_closing", "analytics", "whatsapp"],
            included_whatsapp_credits=200,
            included_serasa_credits=10,
            included_signature_credits=5,
            included_ocr_credits=20,
            included_ai_credits=0,
            sla_hours=24,
            is_active=True,
        )
        async_db_session.add(plan)
        await async_db_session.flush()

    existing_sub = await async_db_session.execute(
        select(TenantSubscription).where(TenantSubscription.tenant_id == 1)
    )
    sub = existing_sub.scalar_one_or_none()
    if sub is None:
        now = datetime.now(timezone.utc)
        async_db_session.add(
            TenantSubscription(
                tenant_id=1,
                plan_id=plan.id,
                status=SubscriptionStatusEnum.active,
                current_period_start=now,
                current_period_end=now + timedelta(days=30),
            )
        )
    # Reconsulta para garantir objetos carregados no contexto atual.
    sub = (await async_db_session.execute(
        select(TenantSubscription).where(TenantSubscription.tenant_id == 1)
    )).scalar_one_or_none()
    if sub is not None and sub.current_period_end is None:
        sub.current_period_start = datetime.now(timezone.utc)
        sub.current_period_end = sub.current_period_start + timedelta(days=30)

    # Wallet
    existing_wallet = await async_db_session.execute(
        select(CreditWallet).where(CreditWallet.tenant_id == 1)
    )
    wallet = existing_wallet.scalar_one_or_none()
    if wallet is None:
        wallet = CreditWallet(
            tenant_id=1,
            whatsapp_credits=200,
            serasa_credits=10,
            signature_credits=5,
            ocr_credits=20,
            ai_credits=0,
        )
        async_db_session.add(wallet)

    await async_db_session.flush()
    await async_db_session.commit()

    lead = Lead(
        id=1,
        tenant_id=1,
        name="Ana Silva",
        stage="proposal",
        source="facebook",
        created_by=1,
    )
    async_db_session.add(lead)
    await async_db_session.commit()
    await async_db_session.refresh(lead)
    return lead


@pytest_asyncio.fixture
async def proposal_fixture(async_db_session: AsyncSession, lead_fixture, available_unit):
    """Proposta aprovada para vincular documentos."""
    from app.models.proposal import Proposal, ProposalStatusEnum
    from decimal import Decimal

    proposal = Proposal(
        tenant_id=1,
        lead_id=lead_fixture.id,
        unit_id=available_unit.id,
        broker_id=3,
        entry_value=Decimal("150000.00"),
        entry_percent=Decimal("20.00"),
        monthly_installments=120,
        monthly_value=Decimal("2500.00"),
        total_value=Decimal("750000.00"),
        discount_value=Decimal("0.00"),
        discount_percent=Decimal("0.00"),
        status=ProposalStatusEnum.approved,
        created_by=3,
    )
    async_db_session.add(proposal)
    await async_db_session.commit()
    await async_db_session.refresh(proposal)
    return proposal


@pytest_asyncio.fixture
async def pending_document(async_db_session: AsyncSession, lead_fixture, proposal_fixture):
    """Documento pendente (ainda não enviado ao OCR)."""
    from app.models.document import Document
    import uuid
    from datetime import datetime, timedelta, timezone

    doc = Document(
        tenant_id=1,
        lead_id=lead_fixture.id,
        proposal_id=proposal_fixture.id,
        type="rg",
        status="pending",
        s3_key="documents/1/test-lead/pend/0.jpg",
        file_url=None,
        file_hash=None,
        file_name=None,
        file_size_kb=None,
        mime_type=None,
        upload_token=str(uuid.uuid4()),
        upload_token_expires_at=datetime.now(timezone.utc) + timedelta(days=7),
        uploaded_by_lead=False,
        created_by=3,
    )
    async_db_session.add(doc)
    await async_db_session.commit()
    await async_db_session.refresh(doc)
    return doc


@pytest_asyncio.fixture
async def uploaded_document(async_db_session: AsyncSession, lead_fixture, proposal_fixture):
    """Documento já enviado ao 'S3', aguardando OCR."""
    from app.models.document import Document
    import uuid
    from datetime import datetime, timedelta, timezone

    doc = Document(
        tenant_id=1,
        lead_id=lead_fixture.id,
        proposal_id=proposal_fixture.id,
        type="cpf",
        status="uploaded",
        ocr_status="pending",
        s3_key=f"documents/1/{lead_fixture.id}/99/{uuid.uuid4()}",
        file_name="cpf.jpg",
        file_size_kb=150,
        mime_type="image/jpeg",
        file_hash=None,
        upload_token=str(uuid.uuid4()),
        upload_token_expires_at=datetime.now(timezone.utc) + timedelta(days=7),
        uploaded_by_lead=True,
        created_by=3,
    )
    async_db_session.add(doc)
    await async_db_session.commit()
    await async_db_session.refresh(doc)
    return doc


@pytest_asyncio.fixture
async def validated_document(async_db_session: AsyncSession, lead_fixture, proposal_fixture):
    """Documento já validado pelo OCR."""
    from app.models.document import Document
    import uuid
    from datetime import datetime, timedelta, timezone

    doc = Document(
        tenant_id=1,
        lead_id=lead_fixture.id,
        proposal_id=proposal_fixture.id,
        type="income_proof",
        status="validated",
        ocr_status="done",
        ocr_data={"name": "ANA SILVA", "cpf": "***masked***", "mock": True},
        ocr_confidence=0.95,
        file_hash="a" * 64,
        s3_key=f"documents/1/{lead_fixture.id}/100/{uuid.uuid4()}",
        file_url="s3://test-bucket/documents/1/1/100/renda.jpg",
        file_name="renda.jpg",
        file_size_kb=250,
        mime_type="image/jpeg",
        upload_token=str(uuid.uuid4()),
        upload_token_expires_at=datetime.now(timezone.utc) + timedelta(days=7),
        uploaded_by_lead=True,
        created_by=3,
    )
    async_db_session.add(doc)
    await async_db_session.commit()
    await async_db_session.refresh(doc)
    return doc


@pytest_asyncio.fixture
async def expired_token_document(async_db_session: AsyncSession, lead_fixture):
    """Documento com token de upload expirado (para upload-url)."""
    from app.models.document import Document
    import uuid
    from datetime import datetime, timedelta, timezone

    doc = Document(
        tenant_id=1,
        lead_id=lead_fixture.id,
        proposal_id=None,
        type="address_proof",
        status="pending",
        s3_key=None,
        upload_token=str(uuid.uuid4()),
        upload_token_expires_at=datetime.now(timezone.utc) - timedelta(hours=1),
        uploaded_by_lead=False,
        created_by=3,
    )
    async_db_session.add(doc)
    await async_db_session.commit()
    await async_db_session.refresh(doc)
    return doc


@pytest_asyncio.fixture
async def expired_reserved_unit(async_db_session: AsyncSession, development):
    """Unidade com reserva já expirada."""
    from app.models.unit import Unit, UnitStatusEnum, UnitTypeEnum
    from decimal import Decimal
    from datetime import datetime, timedelta, timezone

    unit = Unit(
        tenant_id=1,
        development_id=development.id,
        floor=5,
        unit_number="501",
        type=UnitTypeEnum.studio,
        area_m2=Decimal("42.00"),
        base_price=Decimal("380000.00"),
        current_price=Decimal("380000.00"),
        status=UnitStatusEnum.reserved,
        reserved_by=55,
        reserved_until=datetime.now(timezone.utc) - timedelta(minutes=5),
        created_by=1,
    )
    async_db_session.add(unit)
    await async_db_session.commit()
    await async_db_session.refresh(unit)
    return unit


def pytest_sessionfinish(session, exitstatus) -> None:
    """Evita traceback redis.asyncio ao encerrar (loop já fechado pelo pytest-asyncio)."""
    try:
        from app.core.redis_client import reset_redis_pool_sync

        reset_redis_pool_sync()
    except Exception:
        pass
