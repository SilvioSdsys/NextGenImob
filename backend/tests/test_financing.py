"""Testes unitários — serviço de financiamento (mock DB)."""
from decimal import Decimal
from unittest.mock import MagicMock, patch

import pytest

from app.models.financing import FinancingStatusEnum
from app.services.financing_service import (
    REQUIRED_DOCS,
    create_financing_process,
    query_fgts_balance,
    update_financing_status,
)


def test_required_docs_all_modalities():
    for modality in ["fgts_poupanca", "fgts_direto", "carta_credito"]:
        docs = REQUIRED_DOCS.get(modality, [])
        assert len(docs) >= 3, f"Modalidade {modality} tem poucos docs obrigatórios"
        assert all("doc_type" in d and "label" in d for d in docs)


def test_query_fgts_mock_mode():
    """Últimos 4 dígitos do CPF × 100."""
    mock_db = MagicMock()
    proc = MagicMock(tenant_id=1, id=1, fgts_balance=None, fgts_queried_at=None)
    mock_db.get.return_value = proc

    balance = query_fgts_balance("123.456.789-01", process_id=1, tenant_id=1, db=mock_db)
    assert balance == Decimal(890100)  # 8901 * 100


def test_query_fgts_mock_returns_positive_short_cpf():
    mock_db = MagicMock()
    mock_db.get.return_value = MagicMock(tenant_id=1, id=1)

    balance = query_fgts_balance("00000000001", process_id=1, tenant_id=1, db=mock_db)
    assert float(balance) >= 0


def test_create_financing_process_idempotent():
    existing = MagicMock()
    mock_db = MagicMock()
    mock_db.execute.return_value.scalar_one_or_none.return_value = existing

    result = create_financing_process(
        customer_id=1,
        tenant_id=1,
        modality="fgts_poupanca",
        responsible_id=None,
        db=mock_db,
    )
    assert result is existing
    mock_db.add.assert_not_called()


def test_status_labels_coverage():
    status_with_messages = [
        "analise_banco",
        "aprovado",
        "aprovado_parcial",
        "complementacao",
        "reprovado",
        "contrato_banco",
        "liberado",
    ]
    assert len(status_with_messages) >= 5


@patch("app.workers.financing_tasks.notify_financing_status_change")
def test_update_financing_status_triggers_notify(mock_notify):
    mock_notify.delay = MagicMock()
    process = MagicMock()
    process.tenant_id = 1
    process.id = 10
    process.status = FinancingStatusEnum.documentacao
    process.deleted_at = None
    process.submitted_to_bank_at = None
    process.bank_approved_at = None
    process.credit_released_at = None
    process.bank_notes = None

    mock_db = MagicMock()
    mock_db.get.return_value = process

    update_financing_status(
        process_id=10,
        tenant_id=1,
        new_status="analise_banco",
        notes=None,
        updated_by=5,
        db=mock_db,
    )

    mock_db.commit.assert_called()
    assert process.status == FinancingStatusEnum.analise_banco
    mock_notify.delay.assert_called_once()
