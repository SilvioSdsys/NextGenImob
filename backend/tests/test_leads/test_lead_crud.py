"""Testes de CRUD de leads (estrutura; expandir com pytest + banco de teste)."""


def test_lead_filters_dataclass():
    """LeadFilters aceita filtros opcionais."""
    from app.services.lead_service import LeadFilters

    f = LeadFilters(stage="new")
    assert f.stage == "new"


def test_mask_email():
    """Mascaramento de email."""
    from app.schemas.lead import _mask_email

    assert _mask_email("a@b.com") == "a***@b.com"
    assert _mask_email(None) is None


def test_mask_phone():
    """Mascaramento de telefone."""
    from app.schemas.lead import _mask_phone

    assert _mask_phone("11999991234") is not None
    assert _mask_phone(None) is None


def test_normalize_role_broker_variants():
    """RBAC: role do JWT pode variar em caixa; corretor não usa filtro owner_id na query string."""
    from app.core.rbac import CurrentUser
    from app.services.lead_service import _normalize_role, _may_use_owner_id_query_param

    b = CurrentUser(user_id=3, tenant_id=1, role="Broker", permissions=[])
    assert _normalize_role(b) == "broker"
    assert _may_use_owner_id_query_param(b) is False

    m = CurrentUser(user_id=2, tenant_id=1, role="manager", permissions=[])
    assert _may_use_owner_id_query_param(m) is True
