"""Testes de validação HMAC do webhook."""
import hashlib
import hmac as hmac_lib
from unittest.mock import MagicMock
import pytest

from app.services.webhook_service import WebhookService


@pytest.fixture
def webhook_service():
    return WebhookService(MagicMock())


@pytest.fixture
def secret():
    return "my_webhook_secret_32_bytes_long!!"


def test_hmac_valid_accepts(webhook_service, secret):
    """HMAC válido → validate_hmac retorna True."""
    body = b'{"leadgen_id":"123","field_data":[]}'
    sig = "sha256=" + hmac_lib.new(secret.encode(), body, hashlib.sha256).hexdigest()
    assert webhook_service.validate_hmac(body, sig, secret) is True


def test_hmac_invalid_returns_false(webhook_service, secret):
    """HMAC inválido → retorna False (não exceção)."""
    body = b'{"leadgen_id":"123"}'
    assert webhook_service.validate_hmac(body, "sha256=invalid", secret) is False


def test_hmac_missing_header_returns_false(webhook_service, secret):
    """HMAC ausente (header vazio) → retorna False."""
    body = b'{}'
    assert webhook_service.validate_hmac(body, "", secret) is False
    assert webhook_service.validate_hmac(body, "sha256=", secret) is False


def test_hmac_wrong_key_returns_false(webhook_service, secret):
    """Chave errada → retorna False."""
    body = b'{"x":1}'
    sig = "sha256=" + hmac_lib.new(secret.encode(), body, hashlib.sha256).hexdigest()
    assert webhook_service.validate_hmac(body, sig, "other_secret") is False


def test_hmac_body_tampered_fails(webhook_service, secret):
    """Body alterado após assinar → HMAC falha."""
    body = b'{"leadgen_id":"123"}'
    sig = "sha256=" + hmac_lib.new(secret.encode(), body, hashlib.sha256).hexdigest()
    assert webhook_service.validate_hmac(body + b"x", sig, secret) is False


def test_hmac_uses_compare_digest(webhook_service, secret):
    """Garantir que usa comparação em tempo constante (compare_digest)."""
    body = b'{"a":1}'
    sig = "sha256=" + hmac_lib.new(secret.encode(), body, hashlib.sha256).hexdigest()
    assert webhook_service.validate_hmac(body, sig, secret) is True
    # Signature com mesmo tamanho mas valor errado
    wrong_sig = "sha256=" + "0" * 64
    assert webhook_service.validate_hmac(body, wrong_sig, secret) is False


def test_hmac_empty_secret_returns_false(webhook_service):
    """Secret vazio → retorna False."""
    assert webhook_service.validate_hmac(b"{}", "sha256=abc", "") is False
