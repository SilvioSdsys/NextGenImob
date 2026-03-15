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
