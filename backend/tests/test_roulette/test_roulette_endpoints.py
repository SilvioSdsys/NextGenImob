"""Testes de integração dos endpoints da roleta."""
from unittest.mock import MagicMock, patch

import pytest
from fastapi.testclient import TestClient

from app.main import create_app


@pytest.fixture
def client():
    return TestClient(create_app())


def test_roulette_accept_requires_auth(client):
    r = client.post("/api/v1/roulette/accept/999")
    assert r.status_code in (401, 403)


def test_roulette_reject_requires_auth(client):
    r = client.post("/api/v1/roulette/reject/999", json={})
    assert r.status_code in (401, 403)


def test_roulette_config_get_requires_auth(client):
    r = client.get("/api/v1/roulette/config/1")
    assert r.status_code in (401, 403)
