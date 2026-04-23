"""Tasks Celery: reservas expiradas, notificações de propostas, importação de unidades."""
import asyncio
import logging
from datetime import datetime, timedelta, timezone
from typing import Any

from sqlalchemy import select, text

from app.core.database import SessionLocal
from app.core.inventory_ws_manager import inventory_manager
from app.models.lead import Lead
from app.models.notification import Notification, NotificationChannelEnum, NotificationStatusEnum, UserPushToken
from app.models.proposal import Proposal, ProposalStatusEnum
from app.models.unit import Unit, UnitStatusEnum
from app.services.push_service import PushService
from app.services.storage_service import download_bytes
from app.workers.celery_app import celery_app

logger = logging.getLogger(__name__)


def _stale_proposal_lead_display_name(db, lead_id: int) -> str:
    row = db.execute(
        select(Lead).where(Lead.id == lead_id, Lead.deleted_at.is_(None))
    ).scalar_one_or_none()
    if row is not None:
        return row.name
    return f"Lead #{lead_id}"


async def _publish_release_event(unit_id: int, development_id: int) -> None:
    await inventory_manager.publish(
        development_id=development_id,
        event={
            "type": "unit_updated",
            "unit_id": unit_id,
            "development_id": development_id,
            "new_status": "available",
            "reserved_until": None,
            "reason": "timer_expired",
        },
    )


@celery_app.task(
    name="release_expired_reservations",
    queue="inventory",
    bind=True,
    max_retries=2,
    soft_time_limit=30,
)
def release_expired_reservations(self) -> dict:
    """Libera unidades com reserva expirada. Executada a cada 60s pelo Beat."""
    now = datetime.now(timezone.utc)
    released_count = 0
    expired_units: list[Unit] = []

    db = SessionLocal()
    try:
        result = db.execute(
            select(Unit).where(
                Unit.status == UnitStatusEnum.reserved,
                Unit.reserved_until < now,
                Unit.deleted_at.is_(None),
            )
        )
        expired_units = list(result.scalars().all())

        expired_with_broker: list[tuple[Unit, int | None]] = []
        for unit in expired_units:
            broker_id = unit.reserved_by
            expired_with_broker.append((unit, broker_id))
            unit.status = UnitStatusEnum.available
            unit.reserved_until = None
            unit.reserved_by = None
            unit.updated_at = now
            released_count += 1
            logger.info(
                "Reservation expired: unit_id=%s development_id=%s broker=%s",
                unit.id,
                unit.development_id,
                broker_id,
            )

        db.commit()

        for unit in expired_units:
            try:
                asyncio.run(_publish_release_event(unit.id, unit.development_id))
            except Exception as e:
                logger.error("WS publish failed for unit %s: %s", unit.id, e)

        for unit, broker_id in expired_with_broker:
            if broker_id:
                notify_broker_reservation_expired.delay(
                    broker_user_id=broker_id,
                    unit_number=unit.unit_number,
                    tenant_id=unit.tenant_id,
                )
    finally:
        db.close()

    logger.info("release_expired_reservations: %s units released", released_count)
    return {"released": released_count}


@celery_app.task(name="notify_broker_reservation_expired", queue="notifications")
def notify_broker_reservation_expired(
    broker_user_id: int,
    unit_number: str,
    tenant_id: int,
) -> None:
    """Notifica o corretor via push que a reserva expirou."""
    db = SessionLocal()
    try:
        result = db.execute(
            select(UserPushToken).where(
                UserPushToken.user_id == broker_user_id,
                UserPushToken.tenant_id == tenant_id,
                UserPushToken.is_active.is_(True),
            )
        )
        tokens = result.scalars().all()
        if not tokens:
            return
        messages = [
            {
                "to": t.token,
                "title": "Reserva expirada ⏰",
                "body": f"A reserva da Unidade {unit_number} foi liberada automaticamente.",
                "data": {"type": "reservation_expired", "unit_number": unit_number},
                "sound": "default",
                "priority": "normal",
            }
            for t in tokens
        ]
        PushService().send_expo_push(messages)
    finally:
        db.close()


@celery_app.task(
    name="notify_manager_pending_approval",
    queue="notifications",
    bind=True,
    max_retries=3,
    default_retry_delay=30,
)
def notify_manager_pending_approval(
    self,
    proposal_id: int,
    tenant_id: int,
    unit_number: str,
    lead_name: str,
    discount_percent: float,
    discount_value: float,
) -> None:
    """Notifica gerentes/admins sobre proposta aguardando aprovação."""
    db = SessionLocal()
    try:
        result = db.execute(
            select(UserPushToken).where(
                UserPushToken.tenant_id == tenant_id,
                UserPushToken.is_active.is_(True),
            )
        )
        token_rows = result.scalars().all()
        if not token_rows:
            logger.warning("No manager tokens found for tenant %s", tenant_id)
            return

        discount_brl = f"R$ {discount_value:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
        payload = {
            "title": "Proposta aguarda aprovação 📋",
            "body": f"Unidade {unit_number} · {lead_name} · Desconto: {discount_percent:.1f}% ({discount_brl})",
            "data": {
                "type": "proposal_pending_approval",
                "proposal_id": proposal_id,
                "action_url": f"nextgenimob://proposals/{proposal_id}/approve",
            },
            "sound": "default",
            "priority": "high",
            "categoryIdentifier": "PROPOSAL_APPROVAL",
        }
        messages = [
            {"to": t.token, **payload}
            for t in token_rows
        ]
        PushService().send_expo_push(messages)
        for t in token_rows:
            db.add(
                Notification(
                    tenant_id=tenant_id,
                    user_id=t.user_id,
                    channel=NotificationChannelEnum.push,
                    title=payload["title"],
                    body=payload["body"],
                    data=payload["data"],
                    status=NotificationStatusEnum.sent,
                )
            )
        db.commit()
    finally:
        db.close()


@celery_app.task(
    name="notify_admin_pending_approval",
    queue="notifications",
    bind=True,
    max_retries=3,
    default_retry_delay=30,
)
def notify_admin_pending_approval(
    self,
    proposal_id: int,
    tenant_id: int,
    unit_number: str,
    lead_name: str,
    entry_percent: float,
    min_entry_percent: float,
    discount_percent: float,
    discount_value: float,
) -> None:
    """Notifica administradores quando gerente envia proposta fora dos limites (entrada/desconto)."""
    db = SessionLocal()
    try:
        result = db.execute(
            select(UserPushToken).where(
                UserPushToken.tenant_id == tenant_id,
                UserPushToken.is_active.is_(True),
            )
        )
        token_rows = result.scalars().all()
        if not token_rows:
            logger.warning("No admin tokens found for tenant %s", tenant_id)
            return

        discount_brl = f"R$ {discount_value:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
        payload = {
            "title": "Proposta de gerente aguarda aprovação administrativa 📋",
            "body": (
                f"Unidade {unit_number} · {lead_name} · "
                f"Entrada {entry_percent:.1f}% (mín. padrão {min_entry_percent:.1f}%) · "
                f"Desconto {discount_percent:.1f}% ({discount_brl})"
            ),
            "data": {
                "type": "proposal_pending_admin_approval",
                "proposal_id": proposal_id,
                "action_url": f"nextgenimob://proposals/{proposal_id}/approve",
            },
            "sound": "default",
            "priority": "high",
            "categoryIdentifier": "PROPOSAL_ADMIN_APPROVAL",
        }
        messages = [{"to": t.token, **payload} for t in token_rows]
        PushService().send_expo_push(messages)
        for t in token_rows:
            db.add(
                Notification(
                    tenant_id=tenant_id,
                    user_id=t.user_id,
                    channel=NotificationChannelEnum.push,
                    title=payload["title"],
                    body=payload["body"],
                    data=payload["data"],
                    status=NotificationStatusEnum.sent,
                )
            )
        db.commit()
    finally:
        db.close()


@celery_app.task(
    name="notify_broker_proposal_decision",
    queue="notifications",
    bind=True,
    max_retries=3,
    default_retry_delay=30,
)
def notify_broker_proposal_decision(
    self,
    proposal_id: int,
    broker_user_id: int,
    tenant_id: int,
    decision: str,
    unit_number: str,
    rejection_reason: str | None = None,
) -> None:
    """Notifica o corretor quando o gerente aprova ou rejeita a proposta."""
    db = SessionLocal()
    try:
        result = db.execute(
            select(UserPushToken).where(
                UserPushToken.user_id == broker_user_id,
                UserPushToken.tenant_id == tenant_id,
                UserPushToken.is_active.is_(True),
            )
        )
        tokens = result.scalars().all()
        if not tokens:
            return

        if decision == "approved":
            title = "Proposta aprovada ✅"
            body = f"Sua proposta para a Unidade {unit_number} foi aprovada! Avance para o contrato."
        else:
            title = "Proposta rejeitada ❌"
            body = f"Unidade {unit_number}: {rejection_reason or 'Sem motivo informado'}"

        payload_data = {
            "type": f"proposal_{decision}",
            "proposal_id": proposal_id,
            "action_url": f"nextgenimob://proposals/{proposal_id}",
        }
        messages = [
            {
                "to": t.token,
                "title": title,
                "body": body,
                "data": payload_data,
                "sound": "default",
                "priority": "high",
            }
            for t in tokens
        ]
        PushService().send_expo_push(messages)
        for t in tokens:
            db.add(
                Notification(
                    tenant_id=tenant_id,
                    user_id=t.user_id,
                    channel=NotificationChannelEnum.push,
                    title=title,
                    body=body,
                    data=payload_data,
                    status=NotificationStatusEnum.sent,
                )
            )
        db.commit()
    finally:
        db.close()


@celery_app.task(name="alert_admin_stale_proposals", queue="inventory")
def alert_admin_stale_proposals() -> None:
    """Alerta sobre propostas pending_approval há mais de 24h."""
    now = datetime.now(timezone.utc)
    threshold = now - timedelta(hours=24)
    db = SessionLocal()
    try:
        result = db.execute(
            select(Proposal).where(
                Proposal.status == ProposalStatusEnum.pending_approval,
                Proposal.created_at < threshold,
                Proposal.deleted_at.is_(None),
            )
        )
        stale = result.scalars().all()
        for proposal in stale:
            logger.warning(
                "Stale proposal: id=%s tenant=%s age=%s",
                proposal.id,
                proposal.tenant_id,
                now - proposal.created_at,
            )
            unit_number = proposal.unit.unit_number if proposal.unit else ""
            notify_manager_pending_approval.delay(
                proposal_id=proposal.id,
                tenant_id=proposal.tenant_id,
                unit_number=unit_number,
                lead_name=_stale_proposal_lead_display_name(db, proposal.lead_id),
                discount_percent=float(proposal.discount_percent),
                discount_value=float(proposal.discount_value),
            )
    finally:
        db.close()


@celery_app.task(
    name="import_units_from_excel",
    queue="inventory",
    bind=True,
    max_retries=0,
    soft_time_limit=120,
)
def import_units_from_excel(
    self, task_id: str, development_id: int, tenant_id: int, s3_key: str
) -> dict[str, Any]:
    """
    Importa unidades de uma planilha Excel (.xlsx).

    FORMATO ESPERADO DA PLANILHA:
      Colunas obrigatórias:
        unit_number | floor | type | area_m2 | base_price
      Opcionais:
        current_price | floor_plan_x | floor_plan_y | floor_plan_width | floor_plan_height
    """
    VALID_TYPES = {
        "studio",
        "1br",
        "2br",
        "3br",
        "4br",
        "penthouse",
        "commercial",
    }

    db = SessionLocal()
    try:
        import io
        import openpyxl

        try:
            file_bytes = download_bytes(s3_key)
        except Exception as e:  # pragma: no cover - caminho de erro simples
            logger.error("import_units_from_excel: cannot read file %s: %s", s3_key, e)
            return {"error": f"Não foi possível ler o arquivo: {e}"}

        wb = openpyxl.load_workbook(io.BytesIO(file_bytes), read_only=True)
        ws = wb.active
        rows = list(ws.iter_rows(values_only=True))
        if not rows:
            return {"error": "Planilha vazia"}

        header = [str(c).lower().strip() if c else "" for c in rows[0]]
        required = {"unit_number", "floor", "type", "area_m2", "base_price"}
        missing = required - set(header)
        if missing:
            return {"error": f"Colunas obrigatórias faltando: {', '.join(sorted(missing))}"}

        col = {name: header.index(name) for name in header if name}
        data_rows = rows[1:]
        total = len(data_rows)

        imported = 0
        skipped = 0
        errors: list[dict[str, Any]] = []

        for idx, row in enumerate(data_rows, start=2):
            try:
                unit_number_raw = row[col["unit_number"]]
                floor_raw = row[col["floor"]]
                type_raw = row[col["type"]]
                area_raw = row[col["area_m2"]]
                base_price_raw = row[col["base_price"]]

                if unit_number_raw is None:
                    errors.append({"row": idx, "reason": "unit_number vazio"})
                    continue

                unit_number = str(unit_number_raw).strip()
                floor = int(floor_raw)
                u_type = str(type_raw).strip().lower()
                area_m2 = float(area_raw)
                base_price = float(base_price_raw)

                if u_type not in VALID_TYPES:
                    errors.append({"row": idx, "reason": f"Tipo inválido: {u_type}"})
                    continue

                current_price = base_price
                if "current_price" in col and row[col["current_price"]] is not None:
                    current_price = float(row[col["current_price"]])

                def _opt_int(name: str) -> int | None:
                    if name not in col:
                        return None
                    v = row[col[name]]
                    if v is None or str(v).strip() == "":
                        return None
                    return int(v)

                fp_x = _opt_int("floor_plan_x")
                fp_y = _opt_int("floor_plan_y")
                fp_w = _opt_int("floor_plan_width") or 130
                fp_h = _opt_int("floor_plan_height") or 70

                result = db.execute(
                    text(
                        """
                        INSERT INTO units (
                            tenant_id, development_id, floor, unit_number, type,
                            area_m2, base_price, current_price, status,
                            block, section, category,
                            floor_plan_x, floor_plan_y, floor_plan_width, floor_plan_height,
                            created_by
                        )
                        VALUES (
                            :tenant_id, :dev_id, :floor, :unit_number, :type,
                            :area_m2, :base_price, :current_price, 'available',
                            NULL, NULL, 'apartment',
                            :fp_x, :fp_y, :fp_w, :fp_h,
                            1
                        )
                        ON CONFLICT (development_id, unit_number)
                        DO NOTHING
                        RETURNING id
                        """
                    ),
                    {
                        "tenant_id": tenant_id,
                        "dev_id": development_id,
                        "floor": floor,
                        "unit_number": unit_number,
                        "type": u_type,
                        "area_m2": area_m2,
                        "base_price": base_price,
                        "current_price": current_price,
                        "fp_x": fp_x,
                        "fp_y": fp_y,
                        "fp_w": fp_w,
                        "fp_h": fp_h,
                    },
                )
                row_db = result.fetchone()
                if row_db:
                    imported += 1
                else:
                    skipped += 1
            except Exception as e:  # pragma: no cover - erro por linha
                errors.append({"row": idx, "reason": str(e)[:120]})

            processed = idx - 1
            if processed % 50 == 0 or processed == total:
                try:
                    asyncio.run(
                        inventory_manager.publish(
                            development_id=development_id,
                            event={
                                "type": "import_progress",
                                "task_id": task_id,
                                "processed": processed,
                                "total": total,
                                "percent": round(processed / max(total, 1) * 100),
                            },
                        )
                    )
                except Exception as e:  # pragma: no cover - erro de ws não deve quebrar
                    logger.warning("import_units_from_excel: ws progress failed: %s", e)

        db.commit()

        try:
            asyncio.run(
                inventory_manager.publish(
                    development_id=development_id,
                    event={
                        "type": "import_complete",
                        "task_id": task_id,
                        "imported": imported,
                        "skipped": skipped,
                        "errors": errors[:10],
                    },
                )
            )
        except Exception as e:  # pragma: no cover
            logger.warning("import_units_from_excel: ws complete failed: %s", e)

        return {"imported": imported, "skipped": skipped, "errors": errors}
    finally:
        db.close()
