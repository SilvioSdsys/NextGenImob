"""Testes de fluxo do namespace /visit-schedules."""
from __future__ import annotations

from datetime import date, timedelta

import pytest
from httpx import AsyncClient
from sqlalchemy import select

from tests.conftest import auth_headers, make_jwt_payload

VISIT_PERMS = ["leads:read", "leads:update"]


@pytest.mark.asyncio
async def test_visit_schedules_create_list_update_delete_flow(
    client: AsyncClient,
    async_db_session,
    development,
    make_auth_mock,
):
    from app.models.lead import Lead, LeadSourceEnum, LeadStageEnum
    from app.models.lead_interaction import InteractionTypeEnum, LeadInteraction
    from app.models.visit import VisitStatusEnum

    lead = Lead(
        tenant_id=1,
        name="Lead Teste Agenda",
        source=LeadSourceEnum.manual,
        stage=LeadStageEnum.qualified,
        owner_id=1,
        development_interest_id=development.id,
        created_by=1,
    )
    async_db_session.add(lead)
    await async_db_session.commit()
    await async_db_session.refresh(lead)

    payload = make_jwt_payload(user_id=1, tenant_id=1, role="admin", permissions=VISIT_PERMS)
    visit_day = date.today() + timedelta(days=10)

    with make_auth_mock(user_id=1, tenant_id=1, role="admin", permissions=VISIT_PERMS):
        created = await client.post(
            "/api/v1/visit-schedules/",
            headers=auth_headers(payload),
            json={
                "lead_id": int(lead.id),
                "data_visita": visit_day.isoformat(),
                "hora_inicio": "14:00",
                "hora_fim": "15:00",
                "local_tipo": "empreendimento",
                "local_endereco": "Rua Teste, 100",
                "development_id": development.id,
                "observacoes": "Primeira visita",
            },
        )

    assert created.status_code == 201, created.text
    body = created.json()
    assert body["lead_id"] == int(lead.id)
    assert body["broker_id"] == 1
    assert body["status"] == "agendada"
    assert body["local_tipo"] == "empreendimento"
    visit_id = body["id"]

    await async_db_session.refresh(lead)
    assert lead.stage == LeadStageEnum.visit_scheduled

    interaction_row = await async_db_session.execute(
        select(LeadInteraction).where(
            LeadInteraction.lead_id == lead.id,
            LeadInteraction.channel == InteractionTypeEnum.visit,
        )
    )
    interaction = interaction_row.scalar_one_or_none()
    assert interaction is not None
    assert interaction.extra_metadata is not None
    assert interaction.extra_metadata.get("local_tipo") == "empreendimento"

    with make_auth_mock(user_id=1, tenant_id=1, role="admin", permissions=VISIT_PERMS):
        listed = await client.get(
            f"/api/v1/visit-schedules/?data_inicio={visit_day.isoformat()}&status=agendada",
            headers=auth_headers(payload),
        )
    assert listed.status_code == 200, listed.text
    items = listed.json()
    assert isinstance(items, list)
    assert any(v["id"] == visit_id for v in items)
    listed_visit = next(v for v in items if v["id"] == visit_id)
    assert listed_visit["lead_name"] == "Lead Teste Agenda"

    with make_auth_mock(user_id=1, tenant_id=1, role="admin", permissions=VISIT_PERMS):
        by_lead = await client.get(
            f"/api/v1/visit-schedules/lead/{lead.id}",
            headers=auth_headers(payload),
        )
    assert by_lead.status_code == 200, by_lead.text
    by_lead_items = by_lead.json()
    assert any(v["id"] == visit_id for v in by_lead_items)

    with make_auth_mock(user_id=1, tenant_id=1, role="admin", permissions=VISIT_PERMS):
        updated = await client.patch(
            f"/api/v1/visit-schedules/{visit_id}",
            headers=auth_headers(payload),
            json={
                "local_endereco": "Av. Atualizada, 200",
                "status": "confirmada",
                "hora_inicio": "15:30",
            },
        )
    assert updated.status_code == 200, updated.text
    up = updated.json()
    assert up["local_endereco"] == "Av. Atualizada, 200"
    assert up["status"] == "agendada"  # confirmada mapeia para agendada no modelo atual
    assert str(up["hora_inicio"]).startswith("15:30")

    with make_auth_mock(user_id=1, tenant_id=1, role="admin", permissions=VISIT_PERMS):
        deleted = await client.delete(
            f"/api/v1/visit-schedules/{visit_id}",
            headers=auth_headers(payload),
        )
    assert deleted.status_code == 204, deleted.text

    visit_row = await async_db_session.execute(select(Lead).where(Lead.id == lead.id))
    assert visit_row.scalar_one_or_none() is not None

    from app.models.visit import Visit

    vrow = await async_db_session.execute(select(Visit).where(Visit.id == visit_id))
    v = vrow.scalar_one_or_none()
    assert v is not None
    assert v.status == VisitStatusEnum.cancelada

