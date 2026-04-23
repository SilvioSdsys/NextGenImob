"""
Testes Prompt 2-B: Reserva atômica, liberação, validador financeiro, propostas e aprovação.
"""
import asyncio
from contextlib import contextmanager
from decimal import Decimal
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
import pytest_asyncio
from httpx import AsyncClient

from tests.conftest import auth_headers, make_jwt_payload


# ════════════════════════════════════════════════════════════════════════
# BLOCO 1 — RESERVA ATÔMICA
# ════════════════════════════════════════════════════════════════════════

class TestReserveUnit:

    @pytest.mark.asyncio
    async def test_reserve_available_unit_success(
        self, client: AsyncClient, available_unit, make_auth_mock
    ):
        """Reservar unidade disponível retorna 200 com status=reserved."""
        with make_auth_mock(user_id=1, tenant_id=1, role="corretor"):
            with patch(
                "app.core.inventory_ws_manager.inventory_manager.publish",
                new_callable=AsyncMock,
            ) as mock_publish:
                response = await client.patch(
                    f"/api/v1/units/{available_unit.id}/reserve",
                    headers=auth_headers(make_jwt_payload(user_id=1)),
                )

        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "reserved"
        assert data.get("reserved_until") is not None
        assert data["id"] == available_unit.id

        mock_publish.assert_called_once()
        call_args = mock_publish.call_args
        assert call_args.kwargs["event"]["type"] == "unit_updated"
        assert call_args.kwargs["event"]["new_status"] == "reserved"

    @pytest.mark.asyncio
    async def test_reserve_sets_correct_expiry(
        self, client: AsyncClient, available_unit, make_auth_mock
    ):
        """Reserva deve expirar em ~2h a partir de agora."""
        from datetime import datetime, timedelta, timezone

        before = datetime.now(timezone.utc)

        with make_auth_mock(user_id=1, tenant_id=1, role="corretor"):
            with patch(
                "app.core.inventory_ws_manager.inventory_manager.publish",
                new_callable=AsyncMock,
            ):
                response = await client.patch(
                    f"/api/v1/units/{available_unit.id}/reserve",
                    headers=auth_headers(make_jwt_payload()),
                )

        assert response.status_code == 200
        reserved_until = datetime.fromisoformat(
            response.json()["reserved_until"].replace("Z", "+00:00")
        )
        after = datetime.now(timezone.utc)

        expected_min = before + timedelta(hours=1, minutes=59)
        expected_max = after + timedelta(hours=2, minutes=1)
        assert expected_min <= reserved_until <= expected_max

    @pytest.mark.asyncio
    async def test_reserve_already_reserved_returns_409(
        self, client: AsyncClient, reserved_unit, make_auth_mock
    ):
        """Tentar reservar unidade já reservada → 409 com detalhes."""
        with make_auth_mock(user_id=2, tenant_id=1, role="corretor"):
            response = await client.patch(
                f"/api/v1/units/{reserved_unit.id}/reserve",
                headers=auth_headers(make_jwt_payload(user_id=2)),
            )

        assert response.status_code == 409
        detail = response.json()["detail"]
        assert detail["error"] == "already_reserved"
        assert "expires_at" in detail or "reserved_until" in str(detail).lower()

    @pytest.mark.asyncio
    async def test_reserve_sold_unit_returns_409(
        self, client: AsyncClient, async_db_session, development, make_auth_mock
    ):
        """Tentar reservar unidade vendida → 409."""
        from app.models.unit import Unit, UnitStatusEnum, UnitTypeEnum

        sold_unit = Unit(
            tenant_id=1,
            development_id=development.id,
            floor=2,
            unit_number="201",
            type=UnitTypeEnum.one_br,
            area_m2=Decimal("55.00"),
            base_price=Decimal("450000.00"),
            current_price=Decimal("450000.00"),
            status=UnitStatusEnum.sold,
            created_by=1,
        )
        async_db_session.add(sold_unit)
        await async_db_session.commit()
        await async_db_session.refresh(sold_unit)

        with make_auth_mock(user_id=1, tenant_id=1, role="corretor"):
            response = await client.patch(
                f"/api/v1/units/{sold_unit.id}/reserve",
                headers=auth_headers(make_jwt_payload()),
            )

        assert response.status_code == 409
        assert response.json()["detail"]["current_status"] == "sold"

    @pytest.mark.asyncio
    async def test_reserve_unit_from_other_tenant_returns_404(
        self, client: AsyncClient, available_unit, make_auth_mock
    ):
        """Isolamento de tenant: corretor tenant_id=2 não vê unidade do tenant_id=1."""
        with make_auth_mock(user_id=10, tenant_id=2, role="corretor"):
            response = await client.patch(
                f"/api/v1/units/{available_unit.id}/reserve",
                headers=auth_headers(make_jwt_payload(user_id=10, tenant_id=2)),
            )

        assert response.status_code == 404

    @pytest.mark.asyncio
    async def test_reserve_nonexistent_unit_returns_404(
        self, client: AsyncClient, make_auth_mock
    ):
        with make_auth_mock(user_id=1, tenant_id=1, role="corretor"):
            response = await client.patch(
                "/api/v1/units/999999/reserve",
                headers=auth_headers(make_jwt_payload()),
            )
        assert response.status_code == 404

    @pytest.mark.asyncio
    async def test_double_booking_only_one_succeeds(
        self, client: AsyncClient, available_unit, make_auth_mock
    ):
        """
        Requisições simultâneas para reservar a mesma unidade → exatamente 1 retorna 200.
        Com SQLite o SELECT FOR UPDATE pode não serializar; com PostgreSQL deve passar.
        """
        N_CONCURRENT = 20

        with make_auth_mock(user_id=1, tenant_id=1, role="corretor"):
            with patch(
                "app.core.inventory_ws_manager.inventory_manager.publish",
                new_callable=AsyncMock,
            ):

                async def try_reserve(i: int):
                    return await client.patch(
                        f"/api/v1/units/{available_unit.id}/reserve",
                        headers=auth_headers(make_jwt_payload(user_id=i + 1)),
                    )

                responses = await asyncio.gather(
                    *[try_reserve(i) for i in range(N_CONCURRENT)],
                    return_exceptions=True,
                )

        status_codes = [
            r.status_code for r in responses if not isinstance(r, Exception)
        ]
        successes = status_codes.count(200)
        conflicts = status_codes.count(409)

        assert successes == 1, (
            f"Esperava exatamente 1 sucesso, obteve {successes}. "
            f"Distribuição: {successes}x 200, {conflicts}x 409"
        )
        assert conflicts == N_CONCURRENT - 1


# ════════════════════════════════════════════════════════════════════════
# BLOCO 2 — LIBERAÇÃO DE RESERVA
# ════════════════════════════════════════════════════════════════════════

class TestReleaseUnit:

    @pytest.mark.asyncio
    async def test_broker_releases_own_reservation(
        self, client: AsyncClient, async_db_session, development, make_auth_mock
    ):
        """Corretor libera sua própria reserva → 200, status=available."""
        from app.models.unit import Unit, UnitStatusEnum, UnitTypeEnum
        from datetime import datetime, timedelta, timezone

        unit = Unit(
            tenant_id=1,
            development_id=development.id,
            floor=3,
            unit_number="303",
            type=UnitTypeEnum.two_br,
            area_m2=Decimal("75.00"),
            base_price=Decimal("750000.00"),
            current_price=Decimal("750000.00"),
            status=UnitStatusEnum.reserved,
            reserved_by=1,
            reserved_until=datetime.now(timezone.utc) + timedelta(hours=2),
            created_by=1,
        )
        async_db_session.add(unit)
        await async_db_session.commit()
        await async_db_session.refresh(unit)

        with make_auth_mock(
            user_id=1, tenant_id=1, role="corretor",
            permissions=["inventory:read"],
        ):
            with patch(
                "app.core.inventory_ws_manager.inventory_manager.publish",
                new_callable=AsyncMock,
            ):
                response = await client.patch(
                    f"/api/v1/units/{unit.id}/release",
                    headers=auth_headers(make_jwt_payload(user_id=1)),
                )

        assert response.status_code == 200
        assert response.json()["status"] == "available"
        assert response.json().get("reserved_by") is None
        assert response.json().get("reserved_until") is None

    @pytest.mark.asyncio
    async def test_broker_cannot_release_other_broker_reservation(
        self, client: AsyncClient, reserved_unit, make_auth_mock
    ):
        """Corretor (user_id=2) não pode liberar reserva de outro (reserved_by=99)."""
        with make_auth_mock(
            user_id=2, tenant_id=1, role="corretor",
            permissions=["inventory:read"],
        ):
            response = await client.patch(
                f"/api/v1/units/{reserved_unit.id}/release",
                headers=auth_headers(make_jwt_payload(user_id=2)),
            )

        assert response.status_code == 403
        assert response.json()["detail"]["error"] == "not_reservation_owner"

    @pytest.mark.asyncio
    async def test_manager_releases_any_reservation(
        self, client: AsyncClient, reserved_unit, make_auth_mock
    ):
        """Gerente (inventory:release) pode liberar reserva de qualquer corretor."""
        with make_auth_mock(
            user_id=2, tenant_id=1, role="manager",
            permissions=["inventory:read", "inventory:release"],
        ):
            with patch(
                "app.core.inventory_ws_manager.inventory_manager.publish",
                new_callable=AsyncMock,
            ):
                response = await client.patch(
                    f"/api/v1/units/{reserved_unit.id}/release",
                    headers=auth_headers(
                        make_jwt_payload(
                            user_id=2,
                            role="manager",
                            permissions=["inventory:read", "inventory:release"],
                        )
                    ),
                )

        assert response.status_code == 200
        assert response.json()["status"] == "available"

    @pytest.mark.asyncio
    async def test_release_available_unit_returns_422(
        self, client: AsyncClient, available_unit, make_auth_mock
    ):
        """Liberar unidade que não está reservada → 422."""
        with make_auth_mock(
            user_id=1, tenant_id=1, role="corretor",
            permissions=["inventory:read"],
        ):
            response = await client.patch(
                f"/api/v1/units/{available_unit.id}/release",
                headers=auth_headers(make_jwt_payload()),
            )

        assert response.status_code == 422
        assert response.json()["detail"]["error"] == "unit_not_reserved"

    @pytest.mark.asyncio
    async def test_release_broadcasts_ws_event(
        self, client: AsyncClient, async_db_session, development, make_auth_mock
    ):
        """Liberar reserva publica evento unit_updated (broadcast WS)."""
        from app.models.unit import Unit, UnitStatusEnum, UnitTypeEnum
        from datetime import datetime, timedelta, timezone

        unit = Unit(
            tenant_id=1,
            development_id=development.id,
            floor=6,
            unit_number="601",
            type=UnitTypeEnum.penthouse,
            area_m2=Decimal("200.00"),
            base_price=Decimal("2000000.00"),
            current_price=Decimal("2000000.00"),
            status=UnitStatusEnum.reserved,
            reserved_by=1,
            reserved_until=datetime.now(timezone.utc) + timedelta(hours=1),
            created_by=1,
        )
        async_db_session.add(unit)
        await async_db_session.commit()
        await async_db_session.refresh(unit)

        with make_auth_mock(
            user_id=1, tenant_id=1, role="corretor",
            permissions=["inventory:read"],
        ):
            with patch(
                "app.core.inventory_ws_manager.inventory_manager.publish",
                new_callable=AsyncMock,
            ) as mock_pub:
                await client.patch(
                    f"/api/v1/units/{unit.id}/release",
                    headers=auth_headers(make_jwt_payload()),
                )

        mock_pub.assert_called_once()
        event = mock_pub.call_args.kwargs["event"]
        assert event["type"] == "unit_updated"
        assert event["new_status"] == "available"


# ════════════════════════════════════════════════════════════════════════
# BLOCO 3 — CELERY BEAT (simplificado: task existe e retorna estrutura)
# ════════════════════════════════════════════════════════════════════════

class TestReleaseExpiredReservations:

    def test_release_expired_reservations_task_exists(self):
        """Task release_expired_reservations existe e pode ser invocada."""
        from app.workers.inventory_tasks import release_expired_reservations

        assert callable(release_expired_reservations)
        assert release_expired_reservations.name == "release_expired_reservations"


# ════════════════════════════════════════════════════════════════════════
# BLOCO 4 — VALIDADOR FINANCEIRO (unitários, sem banco)
# ════════════════════════════════════════════════════════════════════════

class TestFinancialValidator:

    def _make_development(self, min_entry_percent: str = "20.00", max_discount_percent: str = "5.00"):
        dev = MagicMock()
        dev.min_entry_percent = Decimal(min_entry_percent)
        dev.max_discount_percent = Decimal(max_discount_percent)
        return dev

    def _make_unit(self, current_price: str = "750000.00"):
        unit = MagicMock()
        unit.current_price = Decimal(current_price)
        return unit

    def _valid_proposal_kwargs(self, **overrides):
        base = {
            "unit": self._make_unit("750000.00"),
            "development": self._make_development("20.00", "5.00"),
            "entry_value": Decimal("150000.00"),
            "entry_percent": Decimal("20.00"),
            "monthly_installments": 60,
            "monthly_value": Decimal("10000.00"),
            "balloon_schedule": [],
            "keys_value": None,
            "total_value": Decimal("750000.00"),
            "discount_percent": Decimal("0.00"),
        }
        base.update(overrides)
        return base

    def test_valid_proposal_passes_all_validations(self):
        from app.services.financial_validator import validate_proposal

        result = validate_proposal(**self._valid_proposal_kwargs())

        assert result.is_valid is True
        assert result.requires_approval is False
        assert result.requires_admin is False
        assert result.errors == []

    def test_entry_below_minimum_returns_error(self):
        from app.services.financial_validator import validate_proposal

        result = validate_proposal(
            **self._valid_proposal_kwargs(
                entry_percent=Decimal("10.00"),
                entry_value=Decimal("75000.00"),
            )
        )

        assert result.is_valid is False
        errors = {e["error"] for e in result.errors}
        assert "entry_below_minimum" in errors

        entry_error = next(
            e for e in result.errors if e["error"] == "entry_below_minimum"
        )
        assert entry_error["min_percent"] == 20.0
        assert entry_error["min_value"] == pytest.approx(150000.0, rel=1e-2)

    def test_total_below_minimum_returns_error(self):
        from app.services.financial_validator import validate_proposal

        result = validate_proposal(
            **self._valid_proposal_kwargs(
                total_value=Decimal("500000.00"),
                discount_percent=Decimal("33.00"),
            )
        )

        assert result.is_valid is False
        errors = {e["error"] for e in result.errors}
        assert "total_below_minimum" in errors

    def test_negative_values_return_error(self):
        from app.services.financial_validator import validate_proposal

        result = validate_proposal(
            **self._valid_proposal_kwargs(entry_value=Decimal("-1000.00"))
        )

        assert result.is_valid is False
        errors = {e["error"] for e in result.errors}
        assert "invalid_values" in errors

    def test_inconsistent_math_returns_error(self):
        from app.services.financial_validator import validate_proposal

        result = validate_proposal(
            **self._valid_proposal_kwargs(
                total_value=Decimal("800000.00"),
                entry_value=Decimal("150000.00"),
                monthly_installments=60,
                monthly_value=Decimal("10000.00"),
            )
        )

        assert result.is_valid is False
        errors = {e["error"] for e in result.errors}
        assert "values_inconsistent" in errors

    def test_discount_within_limit_is_valid(self):
        from app.services.financial_validator import validate_proposal

        discount_pct = Decimal("3.00")
        discount_value = Decimal("750000.00") * discount_pct / 100
        final_price = Decimal("750000.00") - discount_value
        entry = final_price * Decimal("20") / 100
        monthly = (final_price - entry) / 60

        result = validate_proposal(
            **self._valid_proposal_kwargs(
                discount_percent=discount_pct,
                entry_value=entry,
                entry_percent=Decimal("20.00"),
                monthly_installments=60,
                monthly_value=monthly,
                total_value=final_price,
            )
        )

        assert result.is_valid is True
        assert result.requires_approval is False

    def test_discount_above_limit_requires_approval(self):
        from app.services.financial_validator import validate_proposal

        discount_pct = Decimal("8.00")
        discount_value = Decimal("750000.00") * discount_pct / 100
        final_price = Decimal("750000.00") - discount_value
        entry = final_price * Decimal("20") / 100
        monthly = (final_price - entry) / 60

        result = validate_proposal(
            **self._valid_proposal_kwargs(
                discount_percent=discount_pct,
                entry_value=entry,
                entry_percent=Decimal("20.00"),
                monthly_installments=60,
                monthly_value=monthly,
                total_value=final_price,
            )
        )

        assert result.is_valid is True
        assert result.requires_approval is True
        assert result.errors == []

    def test_balloon_schedule_included_in_math(self):
        from app.services.financial_validator import validate_proposal

        balloon = [{"date": "2026-06-01", "value": 50000.00}]
        monthly = (
            Decimal("750000.00") - Decimal("150000.00") - Decimal("50000.00")
        ) / 60

        result = validate_proposal(
            **self._valid_proposal_kwargs(
                entry_value=Decimal("150000.00"),
                entry_percent=Decimal("20.00"),
                monthly_installments=60,
                monthly_value=monthly,
                balloon_schedule=balloon,
                total_value=Decimal("750000.00"),
            )
        )

        assert result.is_valid is True
        assert result.total_computed == pytest.approx(
            Decimal("750000.00"), abs=Decimal("1.00")
        )

    def test_multiple_errors_returned_together(self):
        from app.services.financial_validator import validate_proposal

        result = validate_proposal(
            **self._valid_proposal_kwargs(
                entry_percent=Decimal("5.00"),
                entry_value=Decimal("-1000.00"),
                total_value=Decimal("100000.00"),
            )
        )

        assert result.is_valid is False
        assert len(result.errors) >= 2


# ════════════════════════════════════════════════════════════════════════
# BLOCO 5 — ENDPOINTS DE PROPOSTAS
# ════════════════════════════════════════════════════════════════════════

class TestProposalEndpoints:

    def _valid_proposal_body(self, unit_id: int, lead_id: int = 42) -> dict:
        return {
            "lead_id": lead_id,
            "unit_id": unit_id,
            "entry_value": 150000.00,
            "entry_percent": 20.00,
            "monthly_installments": 60,
            "monthly_value": 10000.00,
            "balloon_schedule": [],
            "keys_value": None,
            "total_value": 750000.00,
            "discount_percent": 0.00,
        }

    @pytest.mark.asyncio
    async def test_create_proposal_valid_returns_201(
        self, client: AsyncClient, available_unit, make_auth_mock
    ):
        """Proposta válida retorna 201 com status=draft."""
        with make_auth_mock(user_id=1, tenant_id=1, role="corretor"):
            response = await client.post(
                "/api/v1/proposals/",
                json=self._valid_proposal_body(available_unit.id),
                headers=auth_headers(make_jwt_payload()),
            )

        assert response.status_code == 201
        data = response.json()
        assert data["status"] == "draft"
        assert data["unit_id"] == available_unit.id
        assert data["broker_id"] == 1

    @pytest.mark.asyncio
    async def test_create_proposal_entry_below_minimum_returns_422(
        self, client: AsyncClient, available_unit, make_auth_mock
    ):
        """entry_percent=10 → HTTP 422 com error=entry_below_minimum."""
        body = self._valid_proposal_body(available_unit.id)
        body["entry_percent"] = 10.00
        body["entry_value"] = 75000.00

        with make_auth_mock(user_id=1, tenant_id=1, role="corretor"):
            response = await client.post(
                "/api/v1/proposals/",
                json=body,
                headers=auth_headers(make_jwt_payload()),
            )

        assert response.status_code == 422
        detail = response.json()["detail"]
        assert isinstance(detail, list)
        errors = {e["error"] for e in detail}
        assert "entry_below_minimum" in errors

    @pytest.mark.asyncio
    async def test_create_proposal_inconsistent_values_returns_422(
        self, client: AsyncClient, available_unit, make_auth_mock
    ):
        """Valores matematicamente inconsistentes → 422."""
        body = self._valid_proposal_body(available_unit.id)
        body["total_value"] = 900000.00

        with make_auth_mock(user_id=1, tenant_id=1, role="corretor"):
            response = await client.post(
                "/api/v1/proposals/",
                json=body,
                headers=auth_headers(make_jwt_payload()),
            )

        assert response.status_code == 422
        errors = {e["error"] for e in response.json()["detail"]}
        assert "values_inconsistent" in errors

    @pytest.mark.asyncio
    async def test_create_proposal_discount_above_limit_creates_pending_approval(
        self, client: AsyncClient, available_unit, make_auth_mock
    ):
        """discount_percent=8 (> 5%) → 201 com status=pending_approval e push disparado."""
        discount_pct = 8.00
        discount_value = 750000.00 * discount_pct / 100
        final_price = 750000.00 - discount_value
        entry = final_price * 0.20
        monthly = (final_price - entry) / 60

        body = {
            "lead_id": 42,
            "unit_id": available_unit.id,
            "entry_value": round(entry, 2),
            "entry_percent": 20.00,
            "monthly_installments": 60,
            "monthly_value": round(monthly, 2),
            "balloon_schedule": [],
            "keys_value": None,
            "total_value": round(final_price, 2),
            "discount_percent": discount_pct,
        }

        with make_auth_mock(user_id=1, tenant_id=1, role="corretor"):
            with patch(
                "app.api.v1.proposals.notify_manager_pending_approval"
            ) as mock_notify:
                mock_notify.delay = MagicMock()

                response = await client.post(
                    "/api/v1/proposals/",
                    json=body,
                    headers=auth_headers(make_jwt_payload()),
                )

        assert response.status_code == 201
        data = response.json()
        assert data["status"] == "pending_approval", (
            f"Esperava pending_approval, obteve {data['status']}"
        )
        mock_notify.delay.assert_called_once()

    @pytest.mark.asyncio
    async def test_proposal_unit_from_other_tenant_returns_404(
        self, client: AsyncClient, available_unit, make_auth_mock
    ):
        """Corretor tenant 2 não cria proposta para unit do tenant 1."""
        body = self._valid_proposal_body(available_unit.id)

        with make_auth_mock(user_id=10, tenant_id=2, role="corretor"):
            response = await client.post(
                "/api/v1/proposals/",
                json=body,
                headers=auth_headers(make_jwt_payload(user_id=10, tenant_id=2)),
            )

        assert response.status_code == 404

    @pytest.mark.asyncio
    async def test_simulate_does_not_save_to_database(
        self, client: AsyncClient, available_unit, async_db_session, make_auth_mock
    ):
        """POST /proposals/simulate NÃO cria registro no banco."""
        from sqlalchemy import select
        from app.models.proposal import Proposal

        body = {
            "unit_id": available_unit.id,
            "entry_value": 150000.00,
            "entry_percent": 20.00,
            "monthly_installments": 60,
            "monthly_value": 10000.00,
            "balloon_schedule": [],
            "total_value": 750000.00,
            "discount_percent": 0.00,
        }

        with make_auth_mock(user_id=1, tenant_id=1, role="corretor"):
            response = await client.post(
                "/api/v1/proposals/simulate",
                json=body,
                headers=auth_headers(make_jwt_payload()),
            )

        assert response.status_code == 200
        data = response.json()
        assert data["is_valid"] is True

        result = await async_db_session.execute(select(Proposal))
        proposals = result.scalars().all()
        assert len(proposals) == 0

    @pytest.mark.asyncio
    async def test_simulate_returns_validation_errors(
        self, client: AsyncClient, available_unit, make_auth_mock
    ):
        """Simulate com entrada abaixo do mínimo retorna is_valid=False."""
        body = {
            "unit_id": available_unit.id,
            "entry_value": 50000.00,
            "entry_percent": 7.00,
            "monthly_installments": 60,
            "monthly_value": 11667.00,
            "balloon_schedule": [],
            "total_value": 750000.00,
            "discount_percent": 0.00,
        }

        with make_auth_mock(user_id=1, tenant_id=1, role="corretor"):
            response = await client.post(
                "/api/v1/proposals/simulate",
                json=body,
                headers=auth_headers(make_jwt_payload()),
            )

        assert response.status_code == 200
        data = response.json()
        assert data["is_valid"] is False
        assert len(data["errors"]) > 0


# ════════════════════════════════════════════════════════════════════════
# BLOCO 6 — APROVAÇÃO E REJEIÇÃO DE PROPOSTAS
# ════════════════════════════════════════════════════════════════════════

class TestProposalApprovalWorkflow:

    @pytest_asyncio.fixture
    async def pending_proposal(self, async_db_session, available_unit):
        from app.models.proposal import Proposal, ProposalStatusEnum

        proposal = Proposal(
            tenant_id=1,
            lead_id=42,
            unit_id=available_unit.id,
            broker_id=3,
            entry_value=Decimal("138000.00"),
            entry_percent=Decimal("20.00"),
            monthly_installments=60,
            monthly_value=Decimal("9200.00"),
            balloon_schedule=[],
            total_value=Decimal("690000.00"),
            discount_value=Decimal("60000.00"),
            discount_percent=Decimal("8.00"),
            status=ProposalStatusEnum.pending_approval,
            created_by=3,
        )
        async_db_session.add(proposal)
        await async_db_session.commit()
        await async_db_session.refresh(proposal)
        return proposal

    @pytest.mark.asyncio
    async def test_manager_approves_proposal(
        self, client: AsyncClient, pending_proposal, available_unit, make_auth_mock
    ):
        """Gerente aprova proposta → status=approved + push ao corretor."""
        with make_auth_mock(
            user_id=2, tenant_id=1, role="manager",
            permissions=["proposals:approve"],
        ):
            with patch(
                "app.api.v1.proposals.notify_broker_proposal_decision"
            ) as mock_notify:
                mock_notify.delay = MagicMock()

                response = await client.post(
                    f"/api/v1/proposals/{pending_proposal.id}/approve",
                    headers=auth_headers(
                        make_jwt_payload(
                            user_id=2,
                            role="manager",
                            permissions=["proposals:approve"],
                        )
                    ),
                )

        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "approved"
        assert data["approved_by"] == 2
        assert data["approved_at"] is not None

        mock_notify.delay.assert_called_once()
        call_kwargs = mock_notify.delay.call_args.kwargs
        assert call_kwargs["proposal_id"] == pending_proposal.id
        assert call_kwargs["broker_user_id"] == 3
        assert call_kwargs["tenant_id"] == 1
        assert call_kwargs["decision"] == "approved"
        assert call_kwargs["unit_number"] == available_unit.unit_number

    @pytest.mark.asyncio
    async def test_approve_non_pending_proposal_returns_422(
        self, client: AsyncClient, async_db_session, available_unit, make_auth_mock
    ):
        """Tentar aprovar proposta já aprovada → 422."""
        from app.models.proposal import Proposal, ProposalStatusEnum

        approved = Proposal(
            tenant_id=1,
            lead_id=10,
            unit_id=available_unit.id,
            broker_id=3,
            entry_value=Decimal("150000.00"),
            entry_percent=Decimal("20.00"),
            monthly_installments=60,
            monthly_value=Decimal("10000.00"),
            balloon_schedule=[],
            total_value=Decimal("750000.00"),
            discount_value=Decimal("0"),
            discount_percent=Decimal("0"),
            status=ProposalStatusEnum.approved,
            created_by=3,
        )
        async_db_session.add(approved)
        await async_db_session.commit()
        await async_db_session.refresh(approved)

        with make_auth_mock(
            user_id=2, tenant_id=1, role="manager",
            permissions=["proposals:approve"],
        ):
            response = await client.post(
                f"/api/v1/proposals/{approved.id}/approve",
                headers=auth_headers(
                    make_jwt_payload(
                        user_id=2,
                        role="manager",
                        permissions=["proposals:approve"],
                    )
                ),
            )

        assert response.status_code == 422
        assert response.json()["detail"]["error"] == "proposal_not_pending"

    @pytest.mark.asyncio
    async def test_reject_with_reason_succeeds(
        self, client: AsyncClient, pending_proposal, available_unit, make_auth_mock
    ):
        """Rejeitar com motivo → status=rejected + push ao corretor."""
        with make_auth_mock(
            user_id=2, tenant_id=1, role="manager",
            permissions=["proposals:reject"],
        ):
            with patch(
                "app.api.v1.proposals.notify_broker_proposal_decision"
            ) as mock_notify:
                mock_notify.delay = MagicMock()

                response = await client.post(
                    f"/api/v1/proposals/{pending_proposal.id}/reject",
                    json={
                        "rejection_reason": "Desconto muito alto para este empreendimento."
                    },
                    headers=auth_headers(
                        make_jwt_payload(
                            user_id=2,
                            role="manager",
                            permissions=["proposals:reject"],
                        )
                    ),
                )

        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "rejected"
        assert (
            data["rejection_reason"]
            == "Desconto muito alto para este empreendimento."
        )

        mock_notify.delay.assert_called_once()
        call_kwargs = mock_notify.delay.call_args.kwargs
        assert call_kwargs["decision"] == "rejected"
        assert call_kwargs.get("rejection_reason") is not None

    @pytest.mark.asyncio
    async def test_reject_without_reason_returns_422(
        self, client: AsyncClient, pending_proposal, make_auth_mock
    ):
        """Rejeitar sem rejection_reason → 422."""
        with make_auth_mock(
            user_id=2, tenant_id=1, role="manager",
            permissions=["proposals:reject"],
        ):
            response = await client.post(
                f"/api/v1/proposals/{pending_proposal.id}/reject",
                json={},
                headers=auth_headers(
                    make_jwt_payload(
                        user_id=2,
                        role="manager",
                        permissions=["proposals:reject"],
                    )
                ),
            )

        assert response.status_code == 422

    @pytest.mark.asyncio
    async def test_corretor_cannot_approve(
        self, client: AsyncClient, pending_proposal, make_auth_mock
    ):
        """Corretor sem proposals:approve não pode aprovar."""
        with make_auth_mock(
            user_id=3, tenant_id=1, role="corretor",
            permissions=["proposals:create", "proposals:read"],
        ):
            response = await client.post(
                f"/api/v1/proposals/{pending_proposal.id}/approve",
                headers=auth_headers(
                    make_jwt_payload(
                        user_id=3,
                        permissions=["proposals:create", "proposals:read"],
                    )
                ),
            )

        assert response.status_code == 403

    @pytest.mark.asyncio
    async def test_corretor_sees_only_own_proposals(
        self, client: AsyncClient, async_db_session, available_unit, make_auth_mock
    ):
        """Corretor vê apenas suas próprias propostas."""
        from app.models.proposal import Proposal, ProposalStatusEnum

        for broker_id, lead_id in [(1, 10), (2, 11)]:
            p = Proposal(
                tenant_id=1,
                lead_id=lead_id,
                unit_id=available_unit.id,
                broker_id=broker_id,
                entry_value=Decimal("150000.00"),
                entry_percent=Decimal("20.00"),
                monthly_installments=60,
                monthly_value=Decimal("10000.00"),
                balloon_schedule=[],
                total_value=Decimal("750000.00"),
                discount_value=Decimal("0"),
                discount_percent=Decimal("0"),
                status=ProposalStatusEnum.draft,
                created_by=broker_id,
            )
            async_db_session.add(p)
        await async_db_session.commit()

        with make_auth_mock(
            user_id=1, tenant_id=1, role="corretor",
            permissions=["proposals:read"],
        ):
            response = await client.get(
                "/api/v1/proposals/",
                headers=auth_headers(make_jwt_payload(user_id=1)),
            )

        assert response.status_code == 200
        proposals = response.json()
        broker_ids = {p["broker_id"] for p in proposals}
        assert broker_ids == {1}

    @pytest.mark.asyncio
    async def test_manager_sees_all_proposals(
        self, client: AsyncClient, async_db_session, available_unit, make_auth_mock
    ):
        """Gerente vê todas as propostas do tenant."""
        from app.models.proposal import Proposal, ProposalStatusEnum

        for broker_id, lead_id in [(1, 20), (2, 21), (3, 22)]:
            p = Proposal(
                tenant_id=1,
                lead_id=lead_id,
                unit_id=available_unit.id,
                broker_id=broker_id,
                entry_value=Decimal("150000.00"),
                entry_percent=Decimal("20.00"),
                monthly_installments=60,
                monthly_value=Decimal("10000.00"),
                balloon_schedule=[],
                total_value=Decimal("750000.00"),
                discount_value=Decimal("0"),
                discount_percent=Decimal("0"),
                status=ProposalStatusEnum.draft,
                created_by=broker_id,
            )
            async_db_session.add(p)
        await async_db_session.commit()

        with make_auth_mock(
            user_id=2, tenant_id=1, role="manager",
            permissions=["proposals:read", "proposals:approve"],
        ):
            response = await client.get(
                "/api/v1/proposals/",
                headers=auth_headers(
                    make_jwt_payload(
                        user_id=2,
                        role="manager",
                        permissions=["proposals:read", "proposals:approve"],
                    )
                ),
            )

        assert response.status_code == 200
        proposals = response.json()
        broker_ids = {p["broker_id"] for p in proposals}
        assert len(broker_ids) == 3

    @pytest.mark.asyncio
    async def test_proposal_from_other_tenant_not_visible(
        self, client: AsyncClient, async_db_session, make_auth_mock
    ):
        """Proposta do tenant_id=2 não aparece para tenant_id=1."""
        from app.models.development import Development, DevelopmentStatusEnum
        from app.models.unit import Unit, UnitStatusEnum, UnitTypeEnum
        from app.models.proposal import Proposal, ProposalStatusEnum

        dev2 = Development(
            tenant_id=2,
            name="Dev Tenant 2",
            address="Rua X",
            city="SP",
            state="SP",
            status=DevelopmentStatusEnum.launched,
            total_units=1,
            min_entry_percent=Decimal("20.00"),
            max_discount_percent=Decimal("5.00"),
            created_by=10,
        )
        async_db_session.add(dev2)
        await async_db_session.flush()

        unit2 = Unit(
            tenant_id=2,
            development_id=dev2.id,
            floor=1,
            unit_number="101",
            type=UnitTypeEnum.one_br,
            area_m2=Decimal("50.00"),
            base_price=Decimal("300000.00"),
            current_price=Decimal("300000.00"),
            status=UnitStatusEnum.available,
            created_by=10,
        )
        async_db_session.add(unit2)
        await async_db_session.flush()

        proposal2 = Proposal(
            tenant_id=2,
            lead_id=99,
            unit_id=unit2.id,
            broker_id=10,
            entry_value=Decimal("60000.00"),
            entry_percent=Decimal("20.00"),
            monthly_installments=60,
            monthly_value=Decimal("4000.00"),
            balloon_schedule=[],
            total_value=Decimal("300000.00"),
            discount_value=Decimal("0"),
            discount_percent=Decimal("0"),
            status=ProposalStatusEnum.draft,
            created_by=10,
        )
        async_db_session.add(proposal2)
        await async_db_session.commit()

        with make_auth_mock(
            user_id=1, tenant_id=1, role="manager",
            permissions=["proposals:read", "proposals:approve"],
        ):
            response = await client.get(
                "/api/v1/proposals/",
                headers=auth_headers(
                    make_jwt_payload(
                        user_id=1,
                        tenant_id=1,
                        role="manager",
                        permissions=["proposals:read", "proposals:approve"],
                    )
                ),
            )

        assert response.status_code == 200
        proposals = response.json()
        # Resposta não inclui tenant_id; tenant 1 não vê proposta do tenant 2
        proposal_ids = [p["id"] for p in proposals]
        assert proposal2.id not in proposal_ids
