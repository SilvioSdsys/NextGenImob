"""Configuração do Celery 5 com filas dedicadas."""

# TODO: Vol. 6, Seção 3.3 — produção: revisar DLQ (Dead Letter Queue) para tasks que falham N vezes;
# monitorar filas críticas; task_serializer=json já abaixo — manter alinhado ao broker.

from celery import Celery
from celery.schedules import crontab
from kombu import Queue

from app.core.config import settings

celery_app = Celery(
    "nextgen_imob",
    broker=settings.CELERY_BROKER_URL,
    backend=settings.CELERY_RESULT_BACKEND,
    include=[
        "app.workers.tasks",
        "app.workers.roulette_tasks",
        "app.workers.notification_tasks",
        "app.workers.inventory_tasks",
        "app.workers.ocr_tasks",
        "app.workers.contract_tasks",
        "app.workers.billing_tasks",
        "app.workers.transcription_tasks",
        "app.workers.ai_tasks",
        "app.workers.financing_tasks",
        "app.workers.lgpd_tasks",
    ],
)
celery_app.conf.update(
    task_serializer="json",
    result_serializer="json",
    accept_content=["json"],
    timezone="America/Sao_Paulo",
    enable_utc=True,
    task_queues=(
        Queue("roulette", routing_key="roulette"),
        Queue("notifications", routing_key="notifications"),
        Queue("inventory", routing_key="inventory"),
        Queue("default", routing_key="default"),
    ),
    task_default_queue="default",
    task_routes={
        "app.workers.roulette_tasks.*": {"queue": "roulette"},
        "app.workers.notification_tasks.*": {"queue": "notifications"},
        "app.workers.inventory_tasks.release_expired_reservations": {"queue": "inventory"},
        "app.workers.inventory_tasks.alert_admin_stale_proposals": {"queue": "inventory"},
        "app.workers.inventory_tasks.notify_broker_reservation_expired": {"queue": "notifications"},
        "app.workers.inventory_tasks.notify_manager_pending_approval": {"queue": "notifications"},
        "app.workers.inventory_tasks.notify_admin_pending_approval": {"queue": "notifications"},
        "app.workers.inventory_tasks.notify_broker_proposal_decision": {"queue": "notifications"},
        "app.workers.ocr_tasks.run_ocr": {"queue": "default"},
        "app.workers.ocr_tasks.notify_broker_checklist_complete": {"queue": "notifications"},
        "app.workers.ocr_tasks.send_document_link_to_lead": {"queue": "notifications"},
        "app.workers.contract_tasks.run_credit_check": {"queue": "default"},
        "app.workers.contract_tasks.finalize_sale": {"queue": "default"},
        "app.workers.contract_tasks.poll_clicksign_envelopes": {"queue": "default"},
        "app.workers.contract_tasks._notify_managers_credit_risk": {"queue": "notifications"},
        "app.workers.contract_tasks.send_welcome_email": {"queue": "notifications"},
        "app.workers.contract_tasks._notify_sale_complete": {"queue": "notifications"},
        "app.workers.billing_tasks.*": {"queue": "default"},
        "app.workers.transcription_tasks.transcribe_audio": {"queue": "default"},
    },
    task_acks_late=True,
    task_reject_on_worker_lost=True,
)

# Celery Beat: tarefas periódicas
celery_app.conf.beat_schedule = {
    "release-expired-reservations": {
        "task": "release_expired_reservations",
        "schedule": 60.0,
        "options": {"queue": "inventory"},
    },
    "alert-stale-proposals": {
        "task": "alert_admin_stale_proposals",
        "schedule": 3600.0,
        "options": {"queue": "inventory"},
    },
    "poll-clicksign-envelopes": {
        "task": "poll_clicksign_envelopes",
        "schedule": 3600.0,
        "options": {"queue": "default"},
    },
    # Billing: reset mensal (dia 1, 00:05) e checagem de grace (diária 02:00)
    "billing-reset-monthly-leads": {
        "task": "billing.reset_monthly_leads_counter",
        "schedule": crontab(day_of_month="1", hour=0, minute=5),
        "options": {"queue": "default"},
    },
    "billing-grace-period-check": {
        "task": "billing.check_grace_period_escalation",
        "schedule": crontab(hour=2, minute=0),
        "options": {"queue": "default"},
    },
    "ai-train-lead-scoring-weekly": {
        "task": "ai.train_lead_scoring_model_all_tenants",
        "schedule": crontab(day_of_week="0", hour=3, minute=0),
        "options": {"queue": "default"},
    },
    "ai-warmup-forecast": {
        "task": "ai.warmup_forecast_cache",
        "schedule": crontab(day_of_week="1", hour=6, minute=0),
        "options": {"queue": "default"},
    },
    "erp-retry-failed-syncs": {
        "task": "retry_failed_erp_syncs",
        "schedule": crontab(hour=7, minute=0),
        "options": {"queue": "default"},
    },
    "financing-poll-bank": {
        "task": "financing.poll_bank_status",
        "schedule": crontab(hour=9, minute=0),
        "options": {"queue": "default"},
    },
    "financing-doc-reminders": {
        "task": "financing.send_document_reminders",
        "schedule": crontab(day_of_week="1,4", hour=10, minute=0),
        "options": {"queue": "default"},
    },
    "lgpd-annual-purge": {
        "task": "lgpd.purge_expired_lead_data",
        "schedule": crontab(month_of_year=1, day_of_month=1, hour=2, minute=0),
        "options": {"queue": "default"},
    },
    "lgpd-pending-requests-alert": {
        "task": "lgpd.alert_pending_requests",
        "schedule": crontab(hour=8, minute=0),
        "options": {"queue": "default"},
    },
}
