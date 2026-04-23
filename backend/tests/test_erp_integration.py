"""Testes do serviço ERP (sem Postgres real nos mocks de HTTP)."""

from __future__ import annotations

from unittest.mock import MagicMock, patch

import pytest

from app.models.erp import ERPTypeEnum
from app.services.erp_service import build_sale_payload, send_erp_webhook_sync, sign_payload


def test_sign_payload():
    payload = {"event": "sale_finalized", "customer": {"id": 1}}
    sig = sign_payload(payload, "secret123")
    assert sig.startswith("sha256=")
    assert len(sig) == 71


def test_sign_payload_deterministic():
    payload = {"event": "test"}
    assert sign_payload(payload, "s") == sign_payload(payload, "s")


def test_build_sale_payload_sienge():
    payload = build_sale_payload(
        customer=MagicMock(id=1),
        contract=MagicMock(id=10, fully_signed_at=None, proposal_id=5),
        lead=MagicMock(name="João Silva"),
        unit=MagicMock(
            id=3,
            unit_number="101",
            block="A",
            floor=1,
            area_m2=65.0,
            current_price=350000,
        ),
        proposal=MagicMock(
            total_value=350000,
            entry_value=70000,
            monthly_installments=60,
            monthly_value=4500,
            keys_value=50000,
        ),
        erp_type=ERPTypeEnum.sienge,
        erp_config={"empresa_id": "001", "empreendimento_id": "EMP001"},
    )
    assert payload["event"] == "sale_finalized"
    assert "sienge" in payload
    assert payload["sienge"]["empresa_id"] == "001"
    assert payload["unit"]["number"] == "101"


def test_send_erp_webhook_mock_mode():
    mock_config = MagicMock()
    mock_config.webhook_url = None
    mock_config.tenant_id = 1
    mock_config.erp_type = ERPTypeEnum.generic
    mock_config.id = 1

    mock_db = MagicMock()

    result = send_erp_webhook_sync(
        erp_config=mock_config,
        payload={"event": "test"},
        customer_id=1,
        contract_id=1,
        db=mock_db,
        attempt=1,
    )
    assert result is True
    mock_db.add.assert_called_once()
    mock_db.commit.assert_called_once()


def test_send_erp_webhook_http_success():
    mock_config = MagicMock()
    mock_config.webhook_url = "https://erp.example.com/webhook"
    mock_config.webhook_secret = "secret"
    mock_config.api_key = None
    mock_config.tenant_id = 1
    mock_config.erp_type = ERPTypeEnum.generic
    mock_config.id = 1

    mock_db = MagicMock()

    with patch("httpx.Client") as mock_client:
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.text = '{"ok": true}'
        mock_client.return_value.__enter__.return_value.post.return_value = mock_response

        result = send_erp_webhook_sync(
            erp_config=mock_config,
            payload={"event": "sale_finalized"},
            customer_id=1,
            contract_id=1,
            db=mock_db,
            attempt=1,
        )
    assert result is True


def test_send_erp_webhook_http_failure():
    mock_config = MagicMock()
    mock_config.webhook_url = "https://erp.example.com/webhook"
    mock_config.webhook_secret = None
    mock_config.api_key = None
    mock_config.tenant_id = 1
    mock_config.erp_type = ERPTypeEnum.generic
    mock_config.id = 1

    mock_db = MagicMock()

    with patch("httpx.Client") as mock_client:
        mock_response = MagicMock()
        mock_response.status_code = 500
        mock_response.text = "Internal Server Error"
        mock_client.return_value.__enter__.return_value.post.return_value = mock_response

        result = send_erp_webhook_sync(
            erp_config=mock_config,
            payload={"event": "sale_finalized"},
            customer_id=1,
            contract_id=1,
            db=mock_db,
            attempt=1,
        )
    assert result is False
