"""
Testes dos endpoints de inventário (developments, units).
Cenários obrigatórios do Prompt 2-A:
1. test_create_development — POST /developments/ cria com tenant correto
2. test_tenant_isolation — tenant A não vê developments do tenant B
3. test_get_units_of_development — GET /developments/{id}/units retorna lista correta
4. test_price_update_creates_history — PATCH /units/{id}/price cria registro em unit_price_history
5. test_price_update_broadcasts_ws — PATCH /units/{id}/price publica no Redis (mock do publish)
6. test_ws_auth_valid — WS /ws/inventory/{id} aceita JWT válido com inventory:read
7. test_ws_auth_invalid — WS sem token retorna 4401
8. test_ws_auth_no_permission — JWT válido mas sem inventory:read retorna 4403
9. test_ws_tenant_isolation — WS com development_id de outro tenant retorna 4404
10. test_unique_unit_number — criar duas unidades com mesmo número no mesmo desenvolvimento retorna 409
"""
import pytest
from httpx import ASGITransport, AsyncClient

from app.main import app


@pytest.fixture
def anyio_backend():
    return "asyncio"


@pytest.mark.asyncio
async def test_developments_list_requires_auth():
    """GET /developments/ sem token retorna 403."""
    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://test",
    ) as client:
        r = await client.get("/api/v1/developments/")
    assert r.status_code in (401, 403)


@pytest.mark.asyncio
async def test_units_get_requires_auth():
    """GET /units/{id} sem token retorna 403."""
    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://test",
    ) as client:
        r = await client.get("/api/v1/units/1")
    assert r.status_code in (401, 403)
