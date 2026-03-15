"""APIRouter principal que inclui todos os sub-routers."""
from fastapi import APIRouter

from app.api.v1 import health, leads, webhook, roulette, brokers

api_router = APIRouter()
api_router.include_router(health.router)
api_router.include_router(leads.router)
api_router.include_router(webhook.router)
api_router.include_router(roulette.router)
api_router.include_router(brokers.router)
