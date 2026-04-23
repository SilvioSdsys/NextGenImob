"""
Smoke da API de visitas: criação retorna JSON serializável (sem vazamento ORM),
listagem por lead e PATCH básico.

Exige PostgreSQL (mesma regra de `async_db_session` em conftest).
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest
from httpx import AsyncClient

from tests.conftest import auth_headers, make_jwt_payload

VISIT_PERMS = ["leads:read", "leads:update"]


@pytest.mark.asyncio
async def test_visit_create_list_patch_no_orm_dict_in_json(
    client: AsyncClient,
    async_db_session,
    development,
    make_auth_mock,
):
    from app.models.lead import Lead, LeadSourceEnum, LeadStageEnum

    lead = Lead(
        tenant_id=1,
        name="Lead Teste Visita",
        source=LeadSourceEnum.manual,
        stage=LeadStageEnum.qualified,
        owner_id=1,
        development_interest_id=development.id,
        created_by=1,
    )
    async_db_session.add(lead)
    await async_db_session.commit()
    await async_db_session.refresh(lead)

    future = (datetime.now(timezone.utc) + timedelta(days=14)).isoformat()
    payload = make_jwt_payload(user_id=1, tenant_id=1, role="admin", permissions=VISIT_PERMS)

    with make_auth_mock(user_id=1, tenant_id=1, role="admin", permissions=VISIT_PERMS):
        r = await client.post(
            "/api/v1/visits/",
            headers=auth_headers(payload),
            json={
                "lead_id": int(lead.id),
                "owner_id": 1,
                "development_id": development.id,
                "data_visita": future,
                "tipo_local": "stand",
                "local": "Stand 1",
                "observacoes": "obs inicial",
            },
        )
    assert r.status_code == 201, r.text
    data = r.json()
    assert "_sa_instance_state" not in data
    assert data["tipo_local"] == "stand"
    assert data["local"] == "Stand 1"
    assert data["observacoes"] == "obs inicial"
    vid = data["id"]

    with make_auth_mock(user_id=1, tenant_id=1, role="admin", permissions=VISIT_PERMS):
        r2 = await client.get(
            f"/api/v1/leads/{lead.id}/visits",
            headers=auth_headers(payload),
        )
    assert r2.status_code == 200, r2.text
    listed = r2.json()
    assert isinstance(listed, list)
    assert any(v["id"] == vid for v in listed)

    with make_auth_mock(user_id=1, tenant_id=1, role="admin", permissions=VISIT_PERMS):
        r3 = await client.patch(
            f"/api/v1/visits/{vid}",
            headers=auth_headers(payload),
            json={"local": "Stand atualizado"},
        )
    assert r3.status_code == 200, r3.text
    body = r3.json()
    assert "_sa_instance_state" not in body
    assert body["local"] == "Stand atualizado"
