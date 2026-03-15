"""
Task Celery: notify_broker_new_lead — envia push ao corretor com lead atribuído.
"""
import logging
from datetime import timezone

from sqlalchemy import select

from app.core.database import SessionLocal
from app.models.lead import Lead
from app.models.roulette import RouletteAssignment, RouletteConfig, AssignmentStatusEnum
from app.models.notification import (
    Notification,
    NotificationChannelEnum,
    NotificationStatusEnum,
    UserPushToken,
    PlatformEnum,
)
from app.workers.celery_app import celery_app
from app.services.push_service import PushService

logger = logging.getLogger(__name__)


@celery_app.task(
    name="notify_broker_new_lead",
    queue="notifications",
    bind=True,
    max_retries=3,
    default_retry_delay=5,
)
def notify_broker_new_lead(self, assignment_id: int):
    db = SessionLocal()
    try:
        assignment = (
            db.execute(select(RouletteAssignment).where(RouletteAssignment.id == assignment_id))
        ).scalar_one_or_none()
        if not assignment or assignment.status != AssignmentStatusEnum.pending:
            return
        lead = db.execute(select(Lead).where(Lead.id == assignment.lead_id)).scalar_one_or_none()
        if not lead:
            return
        config = (
            db.execute(
                select(RouletteConfig).where(
                    RouletteConfig.tenant_id == assignment.tenant_id,
                    RouletteConfig.development_id == lead.development_interest_id,
                )
            )
        ).scalar_one_or_none()
        timeout_seconds = config.timeout_seconds if config else 120
        q = select(UserPushToken).where(
            UserPushToken.user_id == assignment.user_id,
            UserPushToken.tenant_id == assignment.tenant_id,
            UserPushToken.platform.in_([PlatformEnum.ios, PlatformEnum.android]),
        )
        if hasattr(UserPushToken, "is_active"):
            q = q.where(UserPushToken.is_active == True)
        tokens = db.execute(q).scalars().all()
        if not tokens:
            notif = Notification(
                tenant_id=assignment.tenant_id,
                user_id=assignment.user_id,
                channel=NotificationChannelEnum.push,
                status=NotificationStatusEnum.failed,
                title="Novo Lead",
                body=f"{lead.name}",
                data={"error_detail": "no_push_token", "assignment_id": assignment_id},
            )
            db.add(notif)
            db.commit()
            logger.warning("notify_broker_no_push_token", extra={"user_id": assignment.user_id})
            return
        score_label = lead.score_label.value if lead.score_label else "Novo"
        source = lead.source.value if hasattr(lead.source, "value") else str(lead.source)
        payload_data = {
            "type": "new_lead",
            "lead_id": lead.id,
            "lead_name": lead.name,
            "source": source,
            "score_label": score_label,
            "timer_seconds": timeout_seconds,
            "assignment_id": assignment.id,
            "action_url": f"nextgenimob://roulette/{assignment.id}",
        }
        messages = []
        for t in tokens:
            messages.append({
                "to": t.token,
                "title": "Novo Lead! 🏠",
                "body": f"{lead.name} - {source} - {score_label}",
                "data": payload_data,
                "sound": "default",
                "badge": 1,
                "channelId": "roulette",
                "priority": "high",
                "_displayInForeground": True,
                "expiration": int(assignment.expires_at.timestamp()),
                "categoryIdentifier": "LEAD_ASSIGNMENT",
            })
        push_svc = PushService()
        receipts = push_svc.send_expo_push(messages)
        push_svc.invalidate_dead_tokens(receipts, tokens, db)
        status = NotificationStatusEnum.sent
        for r in receipts:
            if r.get("status") == "error":
                status = NotificationStatusEnum.failed
                break
        notif = Notification(
            tenant_id=assignment.tenant_id,
            user_id=assignment.user_id,
            channel=NotificationChannelEnum.push,
            status=status,
            title="Novo Lead! 🏠",
            body=f"{lead.name} - {source} - {score_label}",
            data=payload_data,
        )
        db.add(notif)
        db.commit()
        logger.info(
            "notify_broker_sent",
            extra={
                "assignment_id": assignment_id,
                "user_id": assignment.user_id,
                "token_count": len(tokens),
                "status": status.value,
            },
        )
    except Exception as exc:
        logger.exception("notify_broker_new_lead_error")
        raise self.retry(exc=exc, countdown=5)
    finally:
        db.close()
