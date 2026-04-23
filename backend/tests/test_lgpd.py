"""Testes unitários — serviço LGPD (mock DB)."""
from unittest.mock import MagicMock, patch

import pytest

from app.services.lgpd_service import (
    _mask_email,
    _mask_phone,
    anonymize_lead_personal_data,
    generate_lgpd_report,
)


def test_mask_email():
    assert _mask_email("joao@gmail.com") == "jo***@gmail.com"
    assert _mask_email("ab@domain.com") == "ab***@domain.com"
    assert _mask_email("") == "***"


def test_mask_phone():
    assert _mask_phone("11999887766") == "(11) *****-7766"
    assert _mask_phone("(11) 99988-7766") == "(11) *****-7766"
    assert _mask_phone("") == "***"


def test_anonymize_blocks_customer():
    mock_lead = MagicMock()
    mock_customer = MagicMock()
    mock_db = MagicMock()
    seq = iter([mock_lead, mock_customer])

    def _exec(*_a, **_k):
        r = MagicMock()
        r.scalar_one_or_none.return_value = next(seq)
        return r

    mock_db.execute.side_effect = _exec

    with pytest.raises(ValueError, match="contrato assinado"):
        anonymize_lead_personal_data(1, 1, 99, mock_db)


def test_anonymize_without_customer():
    mock_lead = MagicMock()
    mock_db = MagicMock()
    r1 = MagicMock()
    r1.scalar_one_or_none.return_value = mock_lead
    r2 = MagicMock()
    r2.scalar_one_or_none.return_value = None
    mock_db.execute.side_effect = [r1, r2, MagicMock(), MagicMock()]

    result = anonymize_lead_personal_data(1, 1, 99, mock_db)

    assert "anonymized_at" in result
    assert "name" in result["fields_removed"]
    assert "stage" in result["fields_retained"]
    mock_db.commit.assert_called_once()


@patch("app.services.lgpd_service.decrypt_value")
def test_lgpd_report_masks_contact(mock_decrypt):
    mock_decrypt.side_effect = ["joao@gmail.com", "11999887766"]

    mock_lead = MagicMock()
    mock_lead.name = "João Silva"
    mock_lead.email_encrypted = "enc-e"
    mock_lead.phone_encrypted = "enc-p"
    mock_lead.source = MagicMock(value="facebook")
    mock_lead.stage = MagicMock(value="contacted")
    mock_lead.created_at = None
    mock_lead.tags = []

    r_lead = MagicMock()
    r_lead.scalar_one_or_none.return_value = mock_lead
    r_int = MagicMock()
    r_int.scalars.return_value.all.return_value = []
    r_cons = MagicMock()
    r_cons.scalars.return_value.all.return_value = []
    r_aud = MagicMock()
    r_aud.scalars.return_value.all.return_value = []

    mock_db = MagicMock()
    mock_db.execute.side_effect = [r_lead, r_int, r_cons, r_aud]

    report = generate_lgpd_report(1, 1, mock_db)

    assert report["titular"]["email_mascarado"] == "jo***@gmail.com"
    assert "7766" in report["titular"]["telefone_mascarado"]
    assert "base_legal" in report
    assert "prazo_retencao" in report
    assert "contato_dpo" in report


def test_lgpd_report_not_found():
    mock_db = MagicMock()
    r = MagicMock()
    r.scalar_one_or_none.return_value = None
    mock_db.execute.return_value = r

    with pytest.raises(ValueError, match="não encontrado"):
        generate_lgpd_report(999, 1, mock_db)


def test_purge_task_importable():
    from app.workers.lgpd_tasks import purge_expired_lead_data

    assert callable(purge_expired_lead_data)
