"""
Tasks Celery da roleta: assign_lead_to_roulette, check_assignment_timeout,
handlers (no config, disabled, exhausted) e agendamento fora do horário.
"""
import logging
from datetime import datetime, time, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import select

from app.core.database import SessionLocal
from app.models.lead import Lead
from app.models.roulette import (
    RouletteConfig,
    RouletteAssignment,
    AssignmentStatusEnum,
)
from app.models.notification import Notification, NotificationChannelEnum, NotificationStatusEnum
from app.workers.celery_app import celery_app
from app.workers.notification_tasks import notify_broker_new_lead

logger = logging.getLogger(__name__)

DEFAULT_TZ = "America/Sao_Paulo"
DEFAULT_START = time(8, 0)
DEFAULT_END = time(20, 0)


def _get_db():
    return SessionLocal()


def _handle_no_roulette_config(lead_id: int) -> None:
    db = _get_db()
    try:
        lead = db.execute(select(Lead).where(Lead.id == lead_id, Lead.deleted_at.is_(None))).scalar_one_or_none()
        if not lead:
            return
        # Notificar gerentes (role=gerente) — sem tabela users, criamos notificação genérica
        # Por ora: criar uma notificação para um user_id placeholder ou pular
        notif = Notification(
            tenant_id=lead.tenant_id,
            user_id=0,
            channel=NotificationChannelEnum.push,
            status=NotificationStatusEnum.pending,
            title="Lead sem roleta configurada",
            body=f"Lead #{lead_id} chegou mas não há roleta para este empreendimento.",
            data={"type": "no_roulette_config", "lead_id": lead_id, "development_id": lead.development_interest_id},
        )
        db.add(notif)
        db.commit()
        logger.warning("roulette_no_config", extra={"lead_id": lead_id, "development_id": lead.development_interest_id})
    except Exception as e:
        logger.exception("_handle_no_roulette_config_error")
    finally:
        db.close()


def _handle_roulette_disabled(lead_id: int) -> None:
    db = _get_db()
    try:
        lead = db.execute(select(Lead).where(Lead.id == lead_id, Lead.deleted_at.is_(None))).scalar_one_or_none()
        if not lead:
            return
        notif = Notification(
            tenant_id=lead.tenant_id,
            user_id=0,
            channel=NotificationChannelEnum.push,
            status=NotificationStatusEnum.pending,
            title="Roleta desativada",
            body=f"Lead #{lead_id} chegou mas a roleta está desativada para este empreendimento.",
            data={"type": "roulette_disabled", "lead_id": lead_id, "development_id": lead.development_interest_id},
        )
        db.add(notif)
        db.commit()
        logger.warning("roulette_disabled", extra={"lead_id": lead_id, "development_id": lead.development_interest_id})
    except Exception:
        logger.exception("_handle_roulette_disabled_error")
    finally:
        db.close()


def _handle_all_brokers_exhausted(lead_id: int, skip_user_ids: list[int]) -> None:
    db = _get_db()
    try:
        lead = db.execute(select(Lead).where(Lead.id == lead_id, Lead.deleted_at.is_(None))).scalar_one_or_none()
        if not lead:
            return
        notif = Notification(
            tenant_id=lead.tenant_id,
            user_id=0,
            channel=NotificationChannelEnum.push,
            status=NotificationStatusEnum.pending,
            title="Lead sem atendimento",
            body=f"Lead #{lead_id}: {len(skip_user_ids)} corretores recusaram/expiraram.",
            data={"type": "roulette_exhausted", "lead_id": lead_id, "attempt_count": len(skip_user_ids)},
        )
        db.add(notif)
        db.commit()
        logger.warning(
            "roulette_exhausted",
            extra={"lead_id": lead_id, "tentativas": len(skip_user_ids), "skip_user_ids": skip_user_ids},
        )
    except Exception:
        logger.exception("_handle_all_brokers_exhausted_error")
    finally:
        db.close()


def _schedule_for_next_working_hours(
    lead_id: int,
    config: RouletteConfig,
    tenant_timezone: str = DEFAULT_TZ,
) -> None:
    tz = ZoneInfo(tenant_timezone)
    now = datetime.now(tz).replace(tzinfo=None)
    start = config.working_hours_start or DEFAULT_START
    end = config.working_hours_end or DEFAULT_END
    weekend_ok = config.weekend_active
    weekday = now.weekday()
    if not weekend_ok and weekday >= 5:
        days_until_monday = (7 - weekday) % 7
        if days_until_monday == 0:
            days_until_monday = 7
        next_day = now.date() + timedelta(days=days_until_monday)
        target = datetime.combine(next_day, start, tzinfo=tz)
    elif now.time() >= end:
        next_day = now.date() + timedelta(days=1)
        if not weekend_ok and next_day.weekday() >= 5:
            days_until_monday = (7 - next_day.weekday()) % 7
            if days_until_monday == 0:
                days_until_monday = 7
            next_day = next_day + timedelta(days=days_until_monday)
        target = datetime.combine(next_day, start, tzinfo=tz)
    elif now.time() < start:
        target = datetime.combine(now.date(), start, tzinfo=tz)
    else:
        target = now.replace(tzinfo=tz)
    countdown = max(0, int((target - now).total_seconds()))
    assign_lead_to_roulette.apply_async(args=[lead_id], countdown=countdown)
    logger.info(
        "roulette_scheduled",
        extra={"lead_id": lead_id, "scheduled_for": target.isoformat(), "countdown_seconds": countdown},
    )


@celery_app.task(
    name="assign_lead_to_roulette",
    queue="roulette",
    bind=True,
    max_retries=0,
    soft_time_limit=10,
    time_limit=15,
)
def assign_lead_to_roulette(self, lead_id: int, skip_user_ids: list[int] | None = None):
    skip_user_ids = skip_user_ids or []
    db = _get_db()
    try:
        db.info["tenant_id"] = None
        lead = db.execute(select(Lead).where(Lead.id == lead_id, Lead.deleted_at.is_(None))).scalar_one_or_none()
        if not lead:
            logger.warning("assign_lead_lead_not_found", extra={"lead_id": lead_id})
            return
        config = (
            db.execute(
                select(RouletteConfig).where(
                    RouletteConfig.tenant_id == lead.tenant_id,
                    RouletteConfig.development_id == lead.development_interest_id,
                    RouletteConfig.deleted_at.is_(None),
                )
            )
        ).scalar_one_or_none()
        if not config:
            _handle_no_roulette_config(lead_id)
            return
        if not config.is_active:
            _handle_roulette_disabled(lead_id)
            return
        tz_str = DEFAULT_TZ
        start = config.working_hours_start or DEFAULT_START
        end = config.working_hours_end or DEFAULT_END
        weekend_ok = config.weekend_active
        now = datetime.now(ZoneInfo(tz_str))
        if start and end:
            if not weekend_ok and now.weekday() >= 5:
                _schedule_for_next_working_hours(lead_id, config, tz_str)
                return
            if now.time() < start or now.time() >= end:
                _schedule_for_next_working_hours(lead_id, config, tz_str)
                return
        from app.services.roulette_service import RouletteService

        svc = RouletteService(db)
        user_id = svc.select_next_broker(config, lead, skip_user_ids)
        if user_id is None:
            _handle_all_brokers_exhausted(lead_id, skip_user_ids)
            return
        from datetime import timezone

        now_utc = datetime.now(timezone.utc)
        expires_at = now_utc + timedelta(seconds=config.timeout_seconds)
        attempt = len(skip_user_ids) + 1
        assignment = RouletteAssignment(
            tenant_id=lead.tenant_id,
            lead_id=lead_id,
            user_id=user_id,
            expires_at=expires_at,
            status=AssignmentStatusEnum.pending,
            attempt_number=attempt,
        )
        db.add(assignment)
        db.commit()
        db.refresh(assignment)
        notify_broker_new_lead.delay(assignment.id)
        result = check_assignment_timeout.apply_async(
            args=[assignment.id],
            countdown=config.timeout_seconds,
        )
        assignment.celery_task_id = result.id
        db.commit()
        logger.info(
            "roulette_assigned",
            extra={
                "lead_id": lead_id,
                "user_id": user_id,
                "attempt_number": attempt,
                "expires_at": expires_at.isoformat(),
                "distribution_mode": config.distribution_mode.value,
            },
        )
    finally:
        db.close()


@celery_app.task(
    name="notify_manager_no_roulette",
    queue="notifications",
    bind=True,
    max_retries=0,
)
def notify_manager_no_roulette(self, lead_id: int) -> None:
    """Notifica gerente quando não há roleta ativa para o empreendimento."""
    _handle_no_roulette_config(lead_id)


@celery_app.task(
    name="check_assignment_timeout",
    queue="roulette",
    bind=True,
    max_retries=0,
)
def check_assignment_timeout(self, assignment_id: int):
    db = _get_db()
    try:
        assignment = (
            db.execute(
                select(RouletteAssignment).where(RouletteAssignment.id == assignment_id).with_for_update()
            )
        ).scalar_one_or_none()
        if not assignment:
            return
        if assignment.status in (AssignmentStatusEnum.accepted, AssignmentStatusEnum.rejected):
            return
        if assignment.status != AssignmentStatusEnum.pending:
            return
        from datetime import timezone

        assignment.status = AssignmentStatusEnum.expired
        assignment.responded_at = datetime.now(timezone.utc)
        db.commit()
        from app.services.roulette_service import RouletteService

        svc = RouletteService(db)
        svc.mark_broker_temporarily_unavailable(assignment.tenant_id, assignment.user_id, 1800)
        lead_id = assignment.lead_id
        skip_q = (
            select(RouletteAssignment.user_id)
            .where(
                RouletteAssignment.lead_id == lead_id,
                RouletteAssignment.status.in_([AssignmentStatusEnum.expired, AssignmentStatusEnum.rejected]),
            )
            .distinct()
        )
        skip_ids = [r[0] for r in db.execute(skip_q).all()]
        assign_lead_to_roulette.delay(lead_id, skip_user_ids=skip_ids)
        logger.info(
            "roulette_timeout",
            extra={
                "assignment_id": assignment_id,
                "lead_id": assignment.lead_id,
                "user_id": assignment.user_id,
                "attempt_number": assignment.attempt_number,
            },
        )
    except Exception:
        logger.exception("check_assignment_timeout_error")
    finally:
        try:
            db.close()
        except Exception:
            pass
