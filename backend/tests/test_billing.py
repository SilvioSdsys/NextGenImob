"""
Testes Billing / Feature Flipping / Quota (Prompt 0-C).

Roda em SQLite (mesmo padrão de `test_documents_ocr.py`): patch de JSONB/ARRAY/ENUM.
"""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
import pytest_asyncio
import sqlalchemy.sql.sqltypes as sa_types
from httpx import ASGITransport, AsyncClient
from sqlalchemy import JSON, String, create_engine, select
from sqlalchemy.dialects.postgresql import JSONB as PG_JSONB
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import sessionmaker

from app.models.base import Base
from app.core.config import settings
from tests.conftest import TEST_DATABASE_URL, auth_headers, make_jwt_payload

# Registra metadata (billing, tenant, etc.)
import app.models.tenant  # noqa: F401
import app.models.billing  # noqa: F401


@pytest.fixture(autouse=True)
def _billing_tests_no_redis_subscription_cache():
    """
    Evita que `get_tenant_subscription_cached` leia plano antigo do Redis local
    (ex.: Professional) após trocar para Starter no mesmo DB de teste.
    """
    with patch(
        "app.middleware.feature_access.get_redis",
        side_effect=RuntimeError("redis disabled for subscription cache in billing tests"),
    ):
        yield


@pytest_asyncio.fixture(scope="function")
async def async_db_session():
    is_sqlite = "sqlite" in str(TEST_DATABASE_URL)
    if is_sqlite:
        for table in Base.metadata.tables.values():
            for col in table.columns:
                if isinstance(col.type, PG_JSONB):
                    col.type = JSON()
                elif isinstance(col.type, sa_types.ARRAY):
                    col.type = JSON()
                elif col.type.__class__.__name__ == "Enum" or hasattr(col.type, "enums"):
                    col.type = String(50)

    engine = create_async_engine(
        TEST_DATABASE_URL,
        echo=False,
        connect_args={"check_same_thread": False} if is_sqlite else {},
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
    from app.core.database import get_db_public
    from app.core.rbac import get_db
    from app.main import app

    async def override_db():
        async_db_session.info["tenant_id"] = 1
        yield async_db_session

    app.dependency_overrides[get_db] = override_db
    app.dependency_overrides[get_db_public] = override_db

    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://test",
    ) as ac:
        yield ac

    app.dependency_overrides.clear()


@pytest_asyncio.fixture
async def billing_seed(async_db_session: AsyncSession):
    """Tenant 1 + planos Starter/Professional + assinatura + carteira."""
    from app.models.billing import (
        CreditWallet,
        SubscriptionPlan,
        SubscriptionStatusEnum,
        TenantSubscription,
    )
    from app.models.tenant import PlanEnum, Tenant

    async_db_session.add(
        Tenant(
            id=1,
            name="Billing Test",
            slug="billing-test-tenant",
            plan=PlanEnum.starter,
            is_active=True,
        )
    )
    starter = SubscriptionPlan(
        name="Starter",
        price_monthly_brl=297.00,
        max_leads_per_month=500,
        max_active_users=3,
        max_developments=1,
        features_enabled=["lead_engine", "inventory_basic", "analytics_basic"],
        included_whatsapp_credits=0,
        included_serasa_credits=0,
        included_signature_credits=0,
        included_ocr_credits=0,
        included_ai_credits=0,
        sla_hours=72,
        is_active=True,
    )
    professional = SubscriptionPlan(
        name="Professional",
        price_monthly_brl=897.00,
        max_leads_per_month=-1,
        max_active_users=15,
        max_developments=5,
        features_enabled=[
            "lead_engine",
            "inventory",
            "digital_closing",
            "analytics",
            "whatsapp",
        ],
        included_whatsapp_credits=200,
        included_serasa_credits=10,
        included_signature_credits=5,
        included_ocr_credits=20,
        included_ai_credits=0,
        sla_hours=24,
        is_active=True,
    )
    async_db_session.add_all([starter, professional])
    await async_db_session.flush()

    now = datetime.now(timezone.utc)
    sub = TenantSubscription(
        tenant_id=1,
        plan_id=professional.id,
        status=SubscriptionStatusEnum.active,
        current_period_start=now,
        current_period_end=now + timedelta(days=30),
        stripe_subscription_id="sub_test_billing",
    )
    wallet = CreditWallet(
        tenant_id=1,
        whatsapp_credits=200,
        serasa_credits=10,
        signature_credits=5,
        ocr_credits=20,
        ai_credits=0,
    )
    async_db_session.add_all([sub, wallet])
    await async_db_session.commit()


@pytest.mark.asyncio
async def test_feature_not_in_plan_returns_402(
    client: AsyncClient,
    async_db_session: AsyncSession,
    billing_seed,
    make_auth_mock,
):
    from app.models.billing import SubscriptionPlan, TenantSubscription

    starter = (
        await async_db_session.execute(select(SubscriptionPlan).where(SubscriptionPlan.name == "Starter"))
    ).scalar_one()
    sub = (
        await async_db_session.execute(select(TenantSubscription).where(TenantSubscription.tenant_id == 1))
    ).scalar_one()
    sub.plan_id = starter.id
    await async_db_session.commit()
    async_db_session.expire_all()

    payload = make_jwt_payload(
        role="admin",
        permissions=["contracts:generate", "billing:read"],
    )
    with make_auth_mock(
        user_id=1,
        tenant_id=1,
        role="admin",
        permissions=payload["permissions"],
    ):
        response = await client.post(
            "/api/v1/contracts/generate",
            headers=auth_headers(payload),
            json={"proposal_id": 1},
        )
    assert response.status_code == 402
    body = response.json()
    assert body["detail"]["error"] == "feature_not_in_plan"
    assert body["detail"]["feature"] == "digital_closing"


@pytest.mark.asyncio
async def test_grace_period_blocks_write(
    client: AsyncClient,
    async_db_session: AsyncSession,
    billing_seed,
    make_auth_mock,
):
    from app.models.billing import TenantSubscription, SubscriptionStatusEnum

    sub = (
        await async_db_session.execute(select(TenantSubscription).where(TenantSubscription.tenant_id == 1))
    ).scalar_one()
    sub.status = SubscriptionStatusEnum.grace_period
    sub.grace_period_end = datetime.now(timezone.utc) + timedelta(days=5)
    await async_db_session.commit()

    perms = ["leads:create", "leads:read"]
    with make_auth_mock(user_id=3, tenant_id=1, role="corretor", permissions=perms):
        post_resp = await client.post(
            "/api/v1/leads/",
            headers=auth_headers(make_jwt_payload(user_id=3, permissions=perms)),
            json={
                "name": "Novo Lead",
                "email": "novo@test.com",
                "phone": None,
                "source": "manual",
            },
        )
    assert post_resp.status_code == 402
    assert post_resp.json()["detail"]["error"] == "account_read_only"

    with make_auth_mock(user_id=3, tenant_id=1, role="corretor", permissions=["leads:read"]):
        get_resp = await client.get(
            "/api/v1/leads/",
            headers=auth_headers(make_jwt_payload(user_id=3, permissions=["leads:read"])),
        )
    assert get_resp.status_code == 200


@pytest.mark.asyncio
async def test_leads_quota_exceeded_returns_402(
    client: AsyncClient,
    async_db_session: AsyncSession,
    billing_seed,
    make_auth_mock,
):
    from app.models.billing import SubscriptionPlan, TenantSubscription

    starter = (
        await async_db_session.execute(select(SubscriptionPlan).where(SubscriptionPlan.name == "Starter"))
    ).scalar_one()
    sub = (
        await async_db_session.execute(select(TenantSubscription).where(TenantSubscription.tenant_id == 1))
    ).scalar_one()
    sub.plan_id = starter.id
    sub.leads_used_current_month = 500
    await async_db_session.commit()
    async_db_session.expire_all()

    perms = ["leads:create", "leads:read"]
    with make_auth_mock(user_id=3, tenant_id=1, role="corretor", permissions=perms):
        response = await client.post(
            "/api/v1/leads/",
            headers=auth_headers(make_jwt_payload(user_id=3, permissions=perms)),
            json={
                "name": "Lead Extra",
                "email": "extra@test.com",
                "source": "manual",
            },
        )
    assert response.status_code == 402
    assert response.json()["detail"]["error"] == "quota_exceeded"
    assert response.json()["detail"]["resource"] == "leads"


@pytest.mark.asyncio
async def test_billing_webhook_payment_succeeded(
    client: AsyncClient,
    async_db_session: AsyncSession,
    billing_seed,
):
    from app.models.billing import SubscriptionStatusEnum, TenantSubscription

    sub = (
        await async_db_session.execute(select(TenantSubscription).where(TenantSubscription.tenant_id == 1))
    ).scalar_one()
    sub.status = SubscriptionStatusEnum.past_due
    await async_db_session.commit()

    payload = {
        "id": "evt_test_pay_ok_1",
        "type": "invoice.payment_succeeded",
        "data": {
            "object": {
                "subscription": "sub_test_billing",
                "lines": {"data": [{"period": {"end": int(datetime.now(timezone.utc).timestamp())}}]},
            }
        },
    }

    redis = AsyncMock()
    redis.set = AsyncMock(return_value=True)
    redis.delete = AsyncMock(return_value=1)
    with patch("app.api.v1.billing.get_redis", AsyncMock(return_value=redis)):
        with patch("app.workers.billing_tasks.add_monthly_included_credits.delay") as mock_delay:
            response = await client.post(
                "/api/v1/billing/webhook",
                content=json.dumps(payload),
                headers={"content-type": "application/json"},
            )
            assert response.status_code == 200
            mock_delay.assert_called_once_with(1)

    await async_db_session.refresh(sub)
    assert sub.status == SubscriptionStatusEnum.active


@pytest.mark.asyncio
async def test_billing_webhook_idempotent(
    client: AsyncClient,
    billing_seed,
):
    payload = {
        "id": "evt_dup_1",
        "type": "invoice.payment_succeeded",
        "data": {"object": {"subscription": "sub_test_billing"}},
    }
    redis = AsyncMock()
    redis.set = AsyncMock(side_effect=[True, None])
    redis.delete = AsyncMock(return_value=1)
    with patch("app.api.v1.billing.get_redis", AsyncMock(return_value=redis)):
        with patch("app.workers.billing_tasks.add_monthly_included_credits.delay") as mock_delay:
            r1 = await client.post(
                "/api/v1/billing/webhook",
                content=json.dumps(payload),
                headers={"content-type": "application/json"},
            )
            r2 = await client.post(
                "/api/v1/billing/webhook",
                content=json.dumps(payload),
                headers={"content-type": "application/json"},
            )
            assert r1.status_code == 200
            assert r2.status_code == 200
            assert r2.json().get("duplicate") is True
            assert mock_delay.call_count == 1


@pytest.mark.asyncio
async def test_debit_credits_insufficient_balance(async_db_session: AsyncSession, billing_seed):
    from app.models.billing import CreditTypeEnum
    from app.services.billing_service import debit_credits

    ok = await debit_credits(
        tenant_id=1,
        credit_type=CreditTypeEnum.serasa,
        amount=100,
        reference_type="test",
        reference_id=1,
        description="Test",
        user_id=None,
        db=async_db_session,
    )
    assert ok is False


def test_reset_monthly_leads_counter_task():
    from app.models.billing import (
        SubscriptionPlan,
        SubscriptionStatusEnum,
        TenantSubscription,
    )
    from app.models.tenant import PlanEnum, Tenant
    from app.workers.billing_tasks import reset_monthly_leads_counter

    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
    )
    # Patch ARRAY/ENUM for SQLite DDL
    for table in Base.metadata.tables.values():
        for col in table.columns:
            if isinstance(col.type, PG_JSONB):
                col.type = JSON()
            elif isinstance(col.type, sa_types.ARRAY):
                col.type = JSON()
            elif col.type.__class__.__name__ == "Enum" or hasattr(col.type, "enums"):
                col.type = String(50)

    Base.metadata.create_all(engine)
    Session = sessionmaker(bind=engine)
    s = Session()
    try:
        s.add(
            Tenant(
                id=1,
                name="T",
                slug="t-reset",
                plan=PlanEnum.starter,
                is_active=True,
            )
        )
        p = SubscriptionPlan(
            name="Starter",
            price_monthly_brl=297,
            max_leads_per_month=500,
            max_active_users=3,
            max_developments=1,
            features_enabled=["lead_engine"],
            sla_hours=72,
            is_active=True,
        )
        s.add(p)
        s.flush()
        now = datetime.now(timezone.utc)
        s.add(
            TenantSubscription(
                tenant_id=1,
                plan_id=p.id,
                status=SubscriptionStatusEnum.active,
                current_period_start=now,
                current_period_end=now + timedelta(days=30),
                leads_used_current_month=123,
            )
        )
        s.commit()
    finally:
        s.close()

    with patch("app.workers.billing_tasks.sync_session_factory", Session):
        reset_monthly_leads_counter()

    s2 = Session()
    try:
        sub = s2.execute(select(TenantSubscription).where(TenantSubscription.tenant_id == 1)).scalar_one()
        assert sub.leads_used_current_month == 0
    finally:
        s2.close()


@pytest.mark.asyncio
async def test_billing_webhook_invalid_stripe_signature(client: AsyncClient, billing_seed):
    import stripe
    from app.core.config import settings

    with patch.object(settings, "STRIPE_WEBHOOK_SECRET", "whsec_test_secret"):
        with patch(
            "stripe.Webhook.construct_event",
            side_effect=stripe.error.SignatureVerificationError("bad", "sig-header"),
        ):
            response = await client.post(
                "/api/v1/billing/webhook",
                content=b"{}",
                headers={"stripe-signature": "t=0,v1=bad"},
            )
    assert response.status_code == 400
    assert response.json()["detail"] == "Invalid signature"


@pytest.mark.asyncio
async def test_super_admin_metrics(client: AsyncClient, billing_seed, make_auth_mock):
    with make_auth_mock(user_id=99, tenant_id=1, role="super_admin", permissions=[]):
        payload = make_jwt_payload(user_id=99, tenant_id=1, role="super_admin", permissions=[])
        response = await client.get("/api/v1/admin/metrics", headers=auth_headers(payload))
    assert response.status_code == 200
    data = response.json()
    assert "mrr_brl" in data
    assert "tenants_active" in data
    assert "churn_rate_30d" in data
    assert "plan_distribution" in data


@pytest.mark.asyncio
async def test_super_admin_override_add_credits(
    client: AsyncClient,
    billing_seed,
    make_auth_mock,
):
    with make_auth_mock(user_id=99, tenant_id=1, role="super_admin", permissions=[]):
        payload = make_jwt_payload(user_id=99, tenant_id=1, role="super_admin", permissions=[])
        response = await client.post(
            "/api/v1/admin/tenants/1/override",
            headers=auth_headers(payload),
            json={
                "action": "add_credits",
                "params": {"credit_type": "whatsapp", "amount": 100},
                "reason": "Teste de override",
            },
        )
    assert response.status_code == 200

    read_perms = ["billing:read"]
    with make_auth_mock(user_id=1, tenant_id=1, role="admin", permissions=read_perms):
        payload2 = make_jwt_payload(user_id=1, tenant_id=1, role="admin", permissions=read_perms)
        r2 = await client.get("/api/v1/billing/credits", headers=auth_headers(payload2))
    assert r2.status_code == 200
    assert r2.json()["whatsapp_credits"] >= 300


@pytest.mark.asyncio
async def test_regular_admin_cannot_access_super_admin(client: AsyncClient, billing_seed, make_auth_mock):
    perms = ["billing:read", "billing:manage"]
    with make_auth_mock(user_id=1, tenant_id=1, role="admin", permissions=perms):
        payload = make_jwt_payload(user_id=1, tenant_id=1, role="admin", permissions=perms)
        response = await client.get("/api/v1/admin/tenants", headers=auth_headers(payload))
    assert response.status_code == 403


@pytest.mark.asyncio
async def test_credit_purchase_mock_mode(client: AsyncClient, billing_seed, make_auth_mock):
    perms = ["billing:read", "billing:manage"]
    with patch.object(settings, "STRIPE_SECRET_KEY", ""):
        with make_auth_mock(user_id=1, tenant_id=1, role="admin", permissions=perms):
            payload = make_jwt_payload(user_id=1, tenant_id=1, role="admin", permissions=perms)
            response = await client.post(
                "/api/v1/billing/credits/purchase",
                headers=auth_headers(payload),
                json={"credit_type": "whatsapp", "amount": 100},
            )
    assert response.status_code == 200
    data = response.json()
    assert data.get("mock") is True
    assert data.get("new_balance", 0) >= 100


@pytest.mark.asyncio
async def test_billing_invoices_mock(client: AsyncClient, billing_seed, make_auth_mock):
    perms = ["billing:read"]
    with patch.object(settings, "STRIPE_SECRET_KEY", ""):
        with make_auth_mock(user_id=1, tenant_id=1, role="admin", permissions=perms):
            payload = make_jwt_payload(user_id=1, tenant_id=1, role="admin", permissions=perms)
            response = await client.get("/api/v1/billing/invoices", headers=auth_headers(payload))
    assert response.status_code == 200
    body = response.json()
    assert isinstance(body, list)
    assert len(body) == 3
    assert body[0].get("mock") is True


@pytest.mark.asyncio
async def test_tenant_billing_status_no_billing_read(client: AsyncClient, billing_seed, make_auth_mock):
    """Corretor vê status de billing para banner global (sem billing:read)."""
    perms = ["leads:read"]
    with make_auth_mock(user_id=3, tenant_id=1, role="corretor", permissions=perms):
        payload = make_jwt_payload(user_id=3, tenant_id=1, role="corretor", permissions=perms)
        response = await client.get("/api/v1/billing/tenant-billing-status", headers=auth_headers(payload))
    assert response.status_code == 200
    data = response.json()
    assert "status" in data
    assert "show_payment_banner" in data

