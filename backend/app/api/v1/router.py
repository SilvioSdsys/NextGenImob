"""APIRouter principal que inclui todos os sub-routers."""
from fastapi import APIRouter

from app.core.config import settings
from app.api.v1 import (
    health,
    leads,
    webhook,
    roulette,
    brokers,
    developments,
    units,
    inventory_ws,
    proposals,
    documents,
    contracts,
    credit,
    billing,
    admin,
    ai,
    analytics,
    erp_config,
    erp_webhooks,
    financing,
    lgpd,
    visits,
    visit_schedules,
)

api_router = APIRouter()
api_router.include_router(health.router)
api_router.include_router(leads.router)
api_router.include_router(webhook.router)
api_router.include_router(roulette.router)
api_router.include_router(brokers.router)
api_router.include_router(developments.router)
api_router.include_router(units.router)
api_router.include_router(inventory_ws.router)
api_router.include_router(proposals.router)
api_router.include_router(documents.router)
api_router.include_router(contracts.router)
api_router.include_router(credit.router)
api_router.include_router(billing.router)
api_router.include_router(admin.router)
api_router.include_router(ai.router)
api_router.include_router(analytics.router)
api_router.include_router(erp_config.router)
api_router.include_router(erp_webhooks.router)
api_router.include_router(financing.router)
api_router.include_router(lgpd.router)
api_router.include_router(visits.router)
api_router.include_router(visit_schedules.router)
if settings.USE_LOCAL_STORAGE:
    from app.api.v1 import local_storage
    api_router.include_router(local_storage.router)
