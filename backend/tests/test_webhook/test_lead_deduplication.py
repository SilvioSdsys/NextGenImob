"""Testes de deduplicação de leads no webhook."""
import pytest
from unittest.mock import MagicMock, patch

from sqlalchemy import select
from app.models.lead import Lead, LeadSourceEnum, LeadStageEnum
from app.models.development import Development
from app.models.tenant import Tenant
from app.services.webhook_service import WebhookService
from app.core.encryption import encrypt_value


@pytest.fixture
def db_session_with_models(db_session):
    """Sessão com Tenant e Development (SQLite pode falhar em ENUM/ARRAY)."""
    try:
        t = Tenant(
            id=1,
            name="T1",
            slug="t1",
            webhook_secret="secret_webhook_123",
        )
        db_session.add(t)
        d = Development(
            id=10,
            tenant_id=1,
            name="Dev1",
            address="Rua 1",
            city="SP",
            state="SP",
        )
        db_session.add(d)
        db_session.commit()
    except Exception:
        pytest.skip("Requer modelos com tenant_id/development (PostgreSQL)")
    return db_session


def test_deduplicate_lead_by_phone_encrypted():
    """Mesmo phone (criptografado) → retorna lead existente."""
    db = MagicMock()
    encrypted_phone = encrypt_value("11999991234")
    if not encrypted_phone:
        pytest.skip("ENCRYPTION_KEY não configurada")
    svc = WebhookService(db)
    # Simula query: retorna um lead
    mock_lead = MagicMock()
    mock_lead.id = 5
    db.execute.return_value.scalar_one_or_none.return_value = mock_lead
    result = svc.deduplicate_lead(
        tenant_id=1,
        phone_encrypted=encrypted_phone,
        email_encrypted=None,
        external_id=None,
    )
    assert result is mock_lead


def test_deduplicate_lead_no_match_returns_none():
    """Nenhum match → retorna None."""
    db = MagicMock()
    db.execute.return_value.scalar_one_or_none.return_value = None
    svc = WebhookService(db)
    result = svc.deduplicate_lead(
        tenant_id=1,
        phone_encrypted=encrypt_value("11999991111") or "x",
        email_encrypted=None,
        external_id=None,
    )
    assert result is None


def test_deduplicate_lead_all_none_returns_none():
    """Todos None → retorna None (sem query)."""
    db = MagicMock()
    svc = WebhookService(db)
    result = svc.deduplicate_lead(
        tenant_id=1,
        phone_encrypted=None,
        email_encrypted=None,
        external_id=None,
    )
    assert result is None
    db.execute.assert_not_called()
