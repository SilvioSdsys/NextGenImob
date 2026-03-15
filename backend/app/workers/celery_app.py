"""Configuração do Celery 5 com filas dedicadas."""
from celery import Celery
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
        Queue("default", routing_key="default"),
    ),
    task_default_queue="default",
    task_routes={
        "app.workers.roulette_tasks.*": {"queue": "roulette"},
        "app.workers.notification_tasks.*": {"queue": "notifications"},
    },
    task_acks_late=True,
    task_reject_on_worker_lost=True,
)
